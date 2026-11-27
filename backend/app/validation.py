from collections import Counter
from decimal import Decimal

from .ingest import incomplete_document
from .local_extract import (
    DEDUCTION,
    ESTIMATE,
    EXCL_OVERTIME,
    GROSS,
    INCL_OVERTIME,
    NET,
    OVERTIME_AVAILABILITY,
    SEPARATE,
    classification,
    conditions_in,
    period_in,
    quantity_in,
)
from .models import Claim, Document, Evidence, Extraction, Quantity, Subtype, Topic
from .text_rules import (
    FREE,
    NEGATED_FREE,
    currency_code,
    money_mentions,
    normalized,
    numeric_mentions,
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


def source_span_valid(span: Evidence, document: Document) -> bool:
    if span.document_id != document.id or not set(span.supports) <= EVIDENCE_FIELDS:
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
    claim: Claim, document: Document
) -> tuple[list[str], list[Evidence]]:
    evidence = [
        span for span in claim.evidence_spans if source_span_valid(span, document)
    ]
    if not evidence or len(evidence) != len(claim.evidence_spans):
        return ["EVIDENCE_INVALID"], evidence
    source_map = {
        field: [normalized(span.quote) for span in evidence if field in span.supports]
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

    quantity_values = values(claim.quantity)
    if claim.quantity.kind in {"exact", "min", "max", "range"} and not quantity_values:
        return ["VALUE_UNSPECIFIED"], evidence
    if not quantity_grounded(claim, source_map["quantity"], quantity_values):
        return ["EVIDENCE_INVALID"], evidence

    if claim.period.unit is not None and not any(
        period_in(quote) == claim.period for quote in source_map["period"]
    ):
        return ["EVIDENCE_INVALID"], evidence
    if (
        claim.currency is not None
        and not any(
            currency == claim.currency
            for quote in source_map["currency"] + source_map["quantity"]
            for _, currency in money_mentions(quote)
        )
        and not any(
            currency_code(quote.strip()) == claim.currency
            for quote in source_map["currency"]
        )
    ):
        return ["EVIDENCE_INVALID"], evidence

    conditions = {(condition.kind, condition.value) for condition in claim.conditions}
    observed = {
        (condition.kind, condition.value)
        for quote in source_map["conditions"]
        + [normalized(span.quote) for span in evidence]
        for condition in conditions_in(quote, claim.topic)
    }
    # 全期措辭可被同側具體且有引文的期間例外限制。
    stated = {
        (kind, value) for kind, value in observed if kind != "throughout_contract"
    }
    missing = stated - conditions
    if missing:
        return ["CONTEXT_UNVERIFIED"], evidence
    if conditions - observed:
        return ["EVIDENCE_INVALID"], evidence

    text = " ".join(normalized(span.quote) for span in evidence)
    if claim.tax_basis == "gross" and not GROSS.search(text):
        return ["EVIDENCE_INVALID"], evidence
    if claim.tax_basis == "net" and not NET.search(text):
        return ["EVIDENCE_INVALID"], evidence
    if claim.tax_basis == "unspecified" and (GROSS.search(text) or NET.search(text)):
        return ["CONTEXT_UNVERIFIED"], evidence
    if claim.includes_overtime is True and (
        EXCL_OVERTIME.search(text)
        or not (INCL_OVERTIME.search(text) or OVERTIME_AVAILABILITY.search(text))
    ):
        return ["EVIDENCE_INVALID"], evidence
    if claim.includes_overtime is False and not EXCL_OVERTIME.search(text):
        return ["EVIDENCE_INVALID"], evidence
    if claim.includes_overtime is None and (
        EXCL_OVERTIME.search(text) or INCL_OVERTIME.search(text)
    ):
        return ["CONTEXT_UNVERIFIED"], evidence
    observed_collection = (
        "salary_deduction"
        if DEDUCTION.search(text)
        else "separate_payment"
        if SEPARATE.search(text)
        else "unspecified"
    )
    if (
        claim.topic in {Topic.FOOD, Topic.ACCOMMODATION}
        and claim.collection_method != observed_collection
    ):
        return ["EVIDENCE_INVALID"], evidence
    if (
        claim.quantity.kind == "exact"
        and ESTIMATE.search(text)
        and claim.modality != "estimate"
    ):
        return ["EVIDENCE_INVALID"], evidence
    return [], evidence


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
        return set(decimals) <= {Decimal(value) for value in numeric_mentions(quotes)}
    if any(
        candidate.kind == claim.quantity.kind
        and values(candidate)
        and Decimal(values(candidate)[0]) == decimals[0]
        for candidate in candidates
    ):
        return True
    if claim.quantity.kind == "exact" and decimals[0] == 0:
        return any(
            FREE.search(quote) and not NEGATED_FREE.search(quote) for quote in quotes
        )
    return False


def review_issues(
    extraction: Extraction, document: Document, topic: Topic
) -> list[str]:
    if incomplete_document(document):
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


def validate_extraction(
    extraction: Extraction,
    documents: list[Document],
) -> tuple[dict[str, tuple[list[str], list[Evidence]]], list[Claim]]:
    lookup = {document.id: document for document in documents}
    ids = Counter(claim.claim_id for claim in extraction.claims)
    results: dict[str, tuple[list[str], list[Evidence]]] = {}
    claims: list[Claim] = []
    for claim in extraction.claims:
        if claim.claim_id in results:
            continue
        issues, spans = validation_issues(claim, lookup[claim.document_id])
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
