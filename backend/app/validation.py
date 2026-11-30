import re
from collections import Counter
from decimal import Decimal

from .ingest import ATTACHMENT_PRESENT, OMITTED_ATTACHMENT, incomplete_document
from .local_extract import (
    AFTER_PROBATION,
    DEDUCTION,
    ESTIMATE,
    EXCL_OVERTIME,
    GROSS,
    INCL_OVERTIME,
    NET,
    OVERTIME_AVAILABILITY,
    PROBATION_LENGTH,
    SEPARATE,
    TOPIC_PATTERNS,
    classification,
    collection_in,
    conditions_in,
    first_group,
    month_value,
    payer_in,
    payer_signals,
    periods_in,
    quantity_in,
    without_negated_deduction,
)
from .models import Claim, Document, Evidence, Extraction, Quantity, Subtype, Topic
from .text_rules import (
    CURRENCY,
    currency_code,
    free_in,
    normalized,
)

EVIDENCE_FIELDS = set(Claim.model_fields) - {
    "claim_id",
    "document_id",
    "evidence_spans",
    "translation",
    "condition_review_status",
    "reading_status",
}
PAY_BASES = {
    Subtype.BASE_SALARY: "base",
    Subtype.TOTAL_EARNINGS: "total",
    Subtype.OVERTIME: "overtime",
    Subtype.BONUS: "bonus",
    Subtype.ACCOMMODATION: "fee",
    Subtype.FOOD: "fee",
    Subtype.COMBINED: "fee",
}
QUANTITY_KEY = {"exact": "value", "min": "lower", "max": "upper"}
# 模型可引用段落佐證閱讀或條件檢查狀態；這些欄位不承載數值，只需原文逐字存在。
REVIEW_FIELDS = {"condition_review_status", "reading_status"}


def semantic_text(text: str, model_evidence: bool) -> str:
    """Bounded evidence vocabulary, not permission to trust a model assertion.

    Rewriting is only for checking the cited field; original source spans remain
    untouched. Unsupported paraphrases still require review rather than guessing.
    """
    if not model_evidence:
        return text
    aliases = (
        (r"\bbasic remuneration\b", "base salary"),
        (r"\bliving quarters\b", "accommodation"),
        (r"\bprior to (?:any )?withholding\b", "before deductions"),
        (r"\bwithout (?:any )?overtime(?: pay)?\b", "excluding overtime"),
        (r"\bbilled independently\b", "separate payment"),
        (r"\bwhole calendar month\b", "full month"),
    )
    for pattern, replacement in aliases:
        text = re.sub(pattern, replacement, text, flags=re.I)
    return text


def source_span_valid(span: Evidence, document: Document) -> bool:
    if span.document_id != document.id or not set(span.supports) <= (
        EVIDENCE_FIELDS | REVIEW_FIELDS
    ):
        return False
    return any(
        paragraph.id == span.paragraph_id
        and 0 <= span.start_char < span.end_char <= len(paragraph.text)
        and paragraph.text[span.start_char : span.end_char] == span.quote
        for paragraph in document.paragraphs
    )


def values(quantity: Quantity) -> list[str]:
    if field := QUANTITY_KEY.get(quantity.kind):
        value = getattr(quantity, field, None)
        return [value] if value is not None else []
    if (
        quantity.kind == "range"
        and quantity.lower is not None
        and quantity.upper is not None
    ):
        return [quantity.lower, quantity.upper]
    return []


def validation_issues(
    claim: Claim, document: Document, *, model_evidence: bool = False
) -> tuple[list[str], list[Evidence]]:
    evidence = [
        span for span in claim.evidence_spans if source_span_valid(span, document)
    ]
    if not evidence or len(evidence) != len(claim.evidence_spans):
        return ["EVIDENCE_INVALID"], evidence
    source_map = {
        field: [
            semantic_text(normalized(span.quote), model_evidence)
            for span in evidence
            if field in span.supports
        ]
        for field in EVIDENCE_FIELDS
    }
    source_ids = {span.paragraph_id for span in evidence}
    if claim.reading_status == "uncertain" or any(
        paragraph.reading_status == "uncertain" and paragraph.id in source_ids
        for paragraph in document.paragraphs
    ):
        return ["READING_UNCERTAIN"], evidence
    if claim.reading_status == "incomplete":
        return ["SOURCE_INCOMPLETE"], evidence
    if claim.reading_status == "abstained":
        return ["MODEL_ABSTAIN"], evidence
    if claim.condition_review_status != "reviewed_document_context":
        return ["CONTEXT_UNVERIFIED"], evidence

    topic_quotes = source_map["topic"] + source_map["subtype"]
    recognized = {classification(quote) for quote in topic_quotes}
    if not any(
        item
        and item[0] == claim.topic
        and (item[1] == claim.subtype or claim.subtype == Subtype.UNKNOWN)
        for item in recognized
    ):
        return ["EVIDENCE_INVALID"], evidence
    if claim.pay_basis != "unknown" and PAY_BASES.get(claim.subtype) != claim.pay_basis:
        return ["EVIDENCE_INVALID"], evidence
    if claim.unit is not None and claim.unit != (
        "days" if claim.topic in {Topic.REGULAR_REST, Topic.ANNUAL_LEAVE} else "money"
    ):
        return ["EVIDENCE_INVALID"], evidence

    quantity_values = values(claim.quantity)
    if claim.quantity.kind in {"exact", "min", "max", "range"} and not quantity_values:
        return ["VALUE_UNSPECIFIED"], evidence
    if not quantity_grounded(claim, source_map["quantity"], quantity_values):
        return ["EVIDENCE_INVALID"], evidence

    if claim.period.unit is not None and not (
        any(claim.period in periods_in(quote) for quote in source_map["period"])
        or annual_leave_year(claim, source_map["period"])
    ):
        return ["EVIDENCE_INVALID"], evidence
    if claim.currency is not None:
        currencies = {
            currency_code(match.group())
            for quote in source_map["currency"] + source_map["quantity"]
            for match in re.finditer(CURRENCY, quote, re.I)
        }
        if currencies != {claim.currency}:
            return ["EVIDENCE_INVALID"], evidence

    # 「第 1 個月起」是預設起點，不構成額外條件。
    conditions: set[tuple[str, str]] = {
        (condition.kind, condition.value)
        for condition in claim.conditions
        if (condition.kind, condition.value) != ("service_month_start", "1")
    }
    all_quotes = source_map["conditions"] + [
        semantic_text(normalized(span.quote), model_evidence) for span in evidence
    ]
    observed = probation_phases(
        {
            (condition.kind, condition.value)
            for quote in all_quotes
            for condition in conditions_in(quote, claim.topic)
        },
        all_quotes,
    )
    conditions = probation_equivalents(conditions, all_quotes)
    # 全期措辭可被同側具體且有引文的期間例外限制。
    stated = {
        (kind, value) for kind, value in observed if kind != "throughout_contract"
    }
    missing = stated - conditions
    if missing:
        return ["CONTEXT_UNVERIFIED"], evidence
    if conditions - observed:
        return ["EVIDENCE_INVALID"], evidence
    cited_conditions = probation_phases(
        {
            (condition.kind, condition.value)
            for quote in source_map["conditions"]
            for condition in conditions_in(quote, claim.topic)
        },
        source_map["conditions"],
    )
    if conditions - cited_conditions:
        return ["EVIDENCE_INVALID"], evidence

    text = " ".join(
        semantic_text(normalized(span.quote), model_evidence) for span in evidence
    )
    tax_text = " ".join(source_map["tax_basis"])
    negated_tax = re.search(
        r"\bnot\s+(?:gross|net|before (?:tax|deductions)|after tax)|非稅[前後]|不是稅[前後]",
        text,
    )
    if claim.tax_basis != "unspecified" and (
        negated_tax or GROSS.search(text) and NET.search(text)
    ):
        return ["EVIDENCE_INVALID"], evidence
    if claim.tax_basis == "gross" and (NET.search(text) or not GROSS.search(tax_text)):
        return ["EVIDENCE_INVALID"], evidence
    if claim.tax_basis == "net" and (GROSS.search(text) or not NET.search(tax_text)):
        return ["EVIDENCE_INVALID"], evidence
    if claim.tax_basis == "unspecified" and (GROSS.search(text) or NET.search(text)):
        return ["CONTEXT_UNVERIFIED"], evidence
    if claim.includes_overtime is True and (
        EXCL_OVERTIME.search(text)
        or not (
            INCL_OVERTIME.search(" ".join(source_map["includes_overtime"]))
            or OVERTIME_AVAILABILITY.search(" ".join(source_map["includes_overtime"]))
        )
    ):
        return ["EVIDENCE_INVALID"], evidence
    if claim.includes_overtime is False and not EXCL_OVERTIME.search(
        " ".join(source_map["includes_overtime"])
    ):
        return ["EVIDENCE_INVALID"], evidence
    if claim.includes_overtime is False and INCL_OVERTIME.search(
        EXCL_OVERTIME.sub("", text)
    ):
        return ["EVIDENCE_INVALID"], evidence
    if claim.includes_overtime is None and (
        EXCL_OVERTIME.search(text) or INCL_OVERTIME.search(text)
    ):
        return ["CONTEXT_UNVERIFIED"], evidence
    observed_collection = collection_in(text)
    if (
        claim.topic in {Topic.FOOD, Topic.ACCOMMODATION}
        and claim.collection_method != observed_collection
    ):
        return ["EVIDENCE_INVALID"], evidence
    if claim.topic in {Topic.FOOD, Topic.ACCOMMODATION}:
        if all(payer_signals(text)):
            return ["EVIDENCE_INVALID"], evidence
        if DEDUCTION.search(without_negated_deduction(text)) and SEPARATE.search(text):
            return ["EVIDENCE_INVALID"], evidence
        if (
            claim.collection_method != "unspecified"
            and collection_in(" ".join(source_map["collection_method"]))
            != claim.collection_method
        ):
            return ["EVIDENCE_INVALID"], evidence
        payer = payer_in(text)
        if claim.payer != payer and not worker_pays_separately(claim, text):
            return [
                "CONTEXT_UNVERIFIED"
                if claim.payer == "unspecified" and payer != "unspecified"
                else "EVIDENCE_INVALID"
            ], evidence
        payer_text = " ".join(source_map["payer"])
        if (
            claim.payer != "unspecified"
            and payer_in(payer_text) != claim.payer
            and not worker_pays_separately(claim, payer_text)
        ):
            return ["EVIDENCE_INVALID"], evidence
    if (
        claim.quantity.kind == "exact"
        and ESTIMATE.search(text)
        and claim.modality != "estimate"
    ):
        return ["EVIDENCE_INVALID"], evidence
    return [], evidence


def probation_phases(
    observed: set[tuple[str, str]], quotes: list[str]
) -> set[tuple[str, str]]:
    """Cited probation length plus "after probation" means service month N+1 onward.

    The definition sentence alone reads as months 1..N; once the same claim also
    cites after-probation wording, that end month is the boundary, not a condition.
    """
    if not any(AFTER_PROBATION.search(quote) for quote in quotes):
        return observed
    lengths = {
        value
        for quote in quotes
        if (match := PROBATION_LENGTH.search(quote))
        and (value := month_value(first_group(match))) is not None
    }
    result = set(observed)
    for months in lengths:
        result.discard(("service_month_end", str(months)))
        result.discard(("probation", "during"))
        result |= {("service_month_start", str(months + 1)), ("probation", "after")}
    return result


def probation_equivalents(
    conditions: set[tuple[str, str]], quotes: list[str]
) -> set[tuple[str, str]]:
    """With a cited N-month probation, "after probation" and "month N+1 onward"
    are the same boundary; a claim may use either form."""
    lengths = {
        value
        for quote in quotes
        if (match := PROBATION_LENGTH.search(quote))
        and (value := month_value(first_group(match))) is not None
    }
    result = set(conditions)
    for months in lengths:
        start = ("service_month_start", str(months + 1))
        if ("probation", "after") in result or start in result:
            result |= {("probation", "after"), start}
    return result


def worker_pays_separately(claim: Claim, text: str) -> bool:
    """A fee the cited text says is paid separately, with no employer payer named."""
    return (
        claim.payer == "worker"
        and payer_in(text) == "unspecified"
        and collection_in(text) == "separate_payment"
        and not payer_signals(text)[1]
    )


def annual_leave_year(claim: Claim, quotes: list[str]) -> bool:
    """Annual leave is a yearly entitlement only when the cited text names it."""
    return (
        claim.topic == Topic.ANNUAL_LEAVE
        and claim.period.unit == "year"
        and claim.period.count == "1"
        and any(
            re.search(r"annual leave|特別休假|特休|年假", quote, re.I)
            and not re.search(r"unpaid|無薪|不支薪", quote, re.I)
            for quote in quotes
        )
    )


def quantity_grounded(claim: Claim, quotes: list[str], expected: list[str]) -> bool:
    if not expected:
        return True
    decimals = [Decimal(value) for value in expected]
    if any(value < 0 for value in decimals) or (
        len(decimals) == 2 and decimals[0] > decimals[1]
    ):
        return False
    candidates = [quantity_in(quote, claim.topic)[0] for quote in quotes]
    if claim.quantity.kind == "range":
        return any(
            candidate.kind == "range"
            and [Decimal(value) for value in values(candidate)] == decimals
            for candidate in candidates
        )
    if any(
        candidate.kind == claim.quantity.kind
        and values(candidate)
        and Decimal(values(candidate)[0]) == decimals[0]
        for candidate in candidates
    ):
        return True
    if claim.quantity.kind == "exact" and decimals[0] == 0:
        return any(free_in(quote) for quote in quotes)
    return False


def review_issues(
    extraction: Extraction, document: Document, topic: Topic
) -> list[str]:
    if missing_reference_affects(document, topic):
        return ["SOURCE_INCOMPLETE"]
    reviews = [
        item
        for item in extraction.reviews
        if item.document_id == document.id and item.topic == topic
    ]
    if len(reviews) != 1:
        return ["MODEL_ABSTAIN"]
    review = reviews[0]
    if review.reading_status != "readable":
        return [
            {
                "uncertain": "READING_UNCERTAIN",
                "incomplete": "SOURCE_INCOMPLETE",
                "abstained": "MODEL_ABSTAIN",
            }[review.reading_status]
        ]
    if set(review.inspected_paragraph_ids) != {
        paragraph.id for paragraph in document.paragraphs
    }:
        return ["CONTEXT_UNVERIFIED"]
    return []


def missing_reference_affects(document: Document, topic: Topic) -> bool:
    if not incomplete_document(document):
        return False
    if document.missing_attachment:
        return True
    if any(ATTACHMENT_PRESENT.match(p.text) for p in document.paragraphs):
        return False
    references = [p for p in document.paragraphs if OMITTED_ATTACHMENT.search(p.text)]
    affected: set[Topic] = set()
    for paragraph in references:
        topics = {
            candidate
            for candidate, _, pattern in TOPIC_PATTERNS
            if re.search(pattern, paragraph.text, re.I)
        }
        # Generic references, multi-topic paragraphs and unclear text cannot be
        # safely localized without reading the missing material.
        if len(topics) != 1 or paragraph.reading_status != "readable":
            return True
        affected.update(topics)
    return not references or topic in affected


def validate_extraction(
    extraction: Extraction,
    documents: list[Document],
    *,
    model_evidence: bool = False,
) -> tuple[dict[str, tuple[list[str], list[Evidence]]], list[Claim]]:
    lookup = {document.id: document for document in documents}
    ids = Counter(claim.claim_id for claim in extraction.claims)
    results: dict[str, tuple[list[str], list[Evidence]]] = {}
    claims: list[Claim] = []
    for claim in extraction.claims:
        if claim.claim_id in results:
            continue
        issues, spans = validation_issues(
            claim, lookup[claim.document_id], model_evidence=model_evidence
        )
        if ids[claim.claim_id] != 1:
            issues = ["EVIDENCE_INVALID"]
        results[claim.claim_id] = issues, spans
        if not issues:
            # 標註流程由研究資料管理，模型無權認證翻譯。
            sanitized = claim.model_copy(
                update={
                    "translation": claim.translation.model_copy(
                        update={"status": "machine_unreviewed"}
                    )
                    if claim.translation and claim.translation.en.strip()
                    else None,
                }
            )
            claims.append(sanitized)
    return results, claims
