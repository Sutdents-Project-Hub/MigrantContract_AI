import re
from collections import Counter
from decimal import Decimal

from .ingest import OMITTED_ATTACHMENT, incomplete_document
from .local_extract import (
    AFTER_PROBATION,
    CLAUSE_BREAK,
    COMPLETED_MONTH,
    DAY_AMOUNT,
    DAY_CYCLE,
    DEDUCTION,
    DURATION,
    EN_EMPLOYER,
    EN_WORKER,
    ESTIMATE,
    EXCL_OVERTIME,
    FEE_CONTEXT,
    FULL_TERM,
    GROSS,
    GUARANTEED_MIN,
    INCL_OVERTIME,
    NEGATED_APPLICABILITY,
    NEGATED_DEDUCTION,
    NEGATED_PERIOD,
    NET,
    NO_STATEMENT,
    POSSIBLE_MAX,
    PROBATION,
    SEPARATE,
    SERVICE,
    TERM_EXPIRY,
    TERM_START,
    TOPIC_PATTERNS,
    ZH_EMPLOYER,
    ZH_WORKER,
    classification,
    conditions_in,
    day_amounts,
    has_fee_allowance,
    leave_window,
    month_value,
    overtime_availability,
    payer_signals,
    periods_in,
    probation_months,
    quantity_in,
    without_attendance_minimum,
    without_negated_deduction,
    without_waived_payment,
)
from .models import (
    Claim,
    Condition,
    Document,
    Evidence,
    Extraction,
    Quantity,
    Subtype,
    Topic,
)
from .text_rules import (
    COUNT_PATTERN,
    CURRENCY_MENTION,
    MEAL_RATE,
    NEGATED_FREE,
    NON_FEE_CONTEXT,
    PARTIAL_FEE,
    RANGE_AMOUNT,
    WORKER_WAIVER,
    currency_code,
    free_in,
    money_mentions,
    monthly_installments,
    normalized,
    numeric_mentions,
    parse_numeric_token,
    without_directives,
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
SUBTYPE_TOPICS = {
    subtype: topic for topic, subtype, _ in TOPIC_PATTERNS if subtype != Subtype.UNKNOWN
}
# 模型可引用段落佐證閱讀或條件檢查狀態；這些欄位不承載數值，只需原文逐字存在。
REVIEW_FIELDS = {"condition_review_status", "reading_status"}
FEES = {Topic.FOOD, Topic.ACCOMMODATION}
PERIOD_WORDS = {
    "day": r"日(?!期)|天(?!候)|\bdays?\b|\bdaily\b",
    "week": r"週|周|星期|\bweeks?\b|\bweekly\b",
    "month": r"月|\bmonths?\b|\bmonthly\b",
    "year": r"年|\byears?\b|\byearly\b|\bannual(?:ly)?\b",
    "contract": rf"{FULL_TERM.pattern}|\b(?:contract|employment|service) (?:term|period)\b|(?:聘僱|僱[用傭])全期|(?:合約|契約|受僱|服務|在職)期間",
}
TERM_LENGTH = re.compile(
    rf"\bterm (?:of|spanning)\s+({RANGE_AMOUNT})\s+(months?\b|years?\b)"
)
RECURRING_MONTHLY = re.compile(
    r"每(?:個|一個)?(?:曆)?月|按(?:曆)?月|逐月|\bmonthly\b|"
    r"\b(?:each|per|every|a) (?:calendar )?month\b"
)
LIMITING_PERIOD = re.compile(
    rf"\b(?:only|until|during|before|after|while|through|starting|first|initial|last|next|one[- ]time|non[- ]recurring)\b"
    rf"|\bfor\s+(?:{RANGE_AMOUNT}|an?)\s+(?:days?|weeks?|months?|years?)\b"
    r"|\bnot (?:a |billed |charged |due |paid )?(?:recurring |on a )?monthly\b"
    r"|僅|只限|限於|截至|起算|起至|以前|以後|之後|期間內|期滿|屆滿"
    r"|一次性|不(?:按|逐)月|非按月"
    r"|(?:自|從)[^。；;\n]{0,18}(?:月|日|週|年|入職|入住|報到)(?:起|開始)"
    rf"|(?:前|後|首|最後|接下來)\s*{RANGE_AMOUNT}\s*(?:天|日|週|周|個?月|年)"
)
SINGLE_DAY = re.compile(
    r"\ban?\s+(?:(?:fixed|regular|paid)\s+)?(?:rest day|day(?: off)?)\b"
)
DENIED_QUANTITY = re.compile(
    rf"(?:\b(?:not|never|no longer|isn['’]t|aren['’]t|don['’]t|doesn['’]t)"
    rf"(?:\s+(?:set at|equal to|exactly|get|earn|receive|pay|be paid|entitled to))?\s+"
    rf"|(?:並非|不是|非為|不再是|非|不等於|並不是|不會領到|不享有)\s*)"
    rf"(?:{CURRENCY_MENTION.pattern}\s*)?{COUNT_PATTERN}(?![a-z])",
    re.I,
)
UNCERTAIN_DAYS = re.compile(
    r"\b(?:not|never|no|isn['’]t|aren['’]t) (?:a |any )?(?:guarantee(?:d)?|entitled|fixed|rest|scheduled|granted|allowed)\b"
    r"|\b(?:may|might|subject to|depending on)\b|不保證|未保證|不享有|不給予|不固定|視情況|可能|不得休",
    re.I,
)
OPTIONAL_CURRENCY = rf"(?:(?:{CURRENCY_MENTION.pattern})\s*)?"
RANGE_END = rf"{OPTIONAL_CURRENCY}({RANGE_AMOUNT})(?!\d|[.,/−-]\d)"
RANGE_START = (
    rf"(?<![\d.,+/−-]){OPTIONAL_CURRENCY}({RANGE_AMOUNT})(?!\d|[.,/]\d)"
    rf"\s*{OPTIONAL_CURRENCY}"
)
RANGE_EVIDENCE = (
    re.compile(rf"{RANGE_START}(?:[–—~至到-]|\bto\b)\s*{RANGE_END}", re.I),
    re.compile(rf"\bbetween\s+{RANGE_START}and\s+{RANGE_END}", re.I),
)
MINIMUM_VALUE = re.compile(rf"(?:{GUARANTEED_MIN.pattern})\s*{RANGE_END}")
MAXIMUM_VALUE = re.compile(rf"(?:{POSSIBLE_MAX.pattern})\s*{RANGE_END}")
NEGATED_PAYER = re.compile(
    rf"(?P<worker>{ZH_WORKER}|\b{EN_WORKER}\b)"
    rf"|(?P<employer>{ZH_EMPLOYER}|\b{EN_EMPLOYER}\b)"
)
NO_PAYMENT = re.compile(
    r"^\s*(?:(?:不|無需|無須|毋須|不必)(?:支付|負擔|承擔|分擔|繳納|付費)"
    r"|(?:shall not|do(?:es)? not(?: have to)?|need not|(?:is|are) not required to) (?:pay|contribute|cover)\b"
    r"|(?:pays?|owes?) nothing\b)"
)


def semantic_text(text: str, model_evidence: bool) -> str:
    """Recognize explicit signals in equivalent wording without changing spans."""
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


def topic_supported(claim: Claim, quotes: list[str], *, model_evidence: bool) -> bool:
    if (
        claim.subtype != Subtype.UNKNOWN
        and SUBTYPE_TOPICS[claim.subtype] != claim.topic
        and not (claim.subtype == Subtype.COMBINED and claim.topic in FEES)
    ):
        return False
    classified = [
        (clause, category)
        for quote in quotes
        for clause in CLAUSE_BREAK.split(quote)
        if (category := classification(clause)) is not None
    ]
    recognized = {category for _, category in classified}
    if not model_evidence:
        return any(
            topic == claim.topic
            and (subtype == claim.subtype or claim.subtype == Subtype.UNKNOWN)
            for topic, subtype in recognized
        )
    if claim.topic in FEES and claim.subtype != Subtype.UNKNOWN:
        if any(has_fee_allowance(quote) for quote in quotes):
            fee_clauses = [clause for clause, (topic, _) in classified if topic in FEES]
            if fee_clauses and all(has_fee_allowance(clause) for clause in fee_clauses):
                return False
    # A single quote may name two topics. Do not let incidental references to
    # wages in a fee clause override the fee or split an explicit combined fee.
    recognized.update(
        (topic, subtype)
        for clause, (primary_topic, primary_subtype) in classified
        for topic, subtype, pattern in TOPIC_PATTERNS
        if topic == claim.topic
        and topic != primary_topic
        and subtype != Subtype.UNKNOWN
        and primary_subtype != Subtype.COMBINED
        and re.search(pattern, clause, re.I)
    )
    matching = {
        subtype
        for topic, subtype in recognized
        if topic == claim.topic or claim.topic in FEES and subtype == Subtype.COMBINED
    }
    return (
        not recognized
        or claim.subtype in matching
        or claim.subtype == Subtype.UNKNOWN
        and bool(matching)
        or matching == {Subtype.UNKNOWN}
    )


def phase_fragments(quote: str, topic: Topic) -> list[tuple[str, Condition]]:
    if not any(
        pattern.search(quote) for pattern in (TERM_START, COMPLETED_MONTH, SERVICE)
    ):
        return []
    parts = [
        part
        for part in re.split(r"\s*(?:[。;；]|[、，,](?!\d)|\.(?=\s))\s*", quote)
        if part
    ]
    if len(parts) != 2:
        return []
    windows = [
        (part, phase)
        for part in parts
        for phase in conditions_in(part, topic)
        if phase.kind in {"service_month_start", "service_month_end"}
        and (phase.kind, phase.value) != ("service_month_start", "1")
    ]
    if len(windows) != 2:
        return []
    (early, end), (late, start) = windows
    if not (
        end.kind == "service_month_end"
        and start.kind == "service_month_start"
        and int(end.value) < int(start.value)
        and early != late
    ):
        return []
    return windows


def phase_quote(quote: str, claim: Claim) -> str:
    """Separate an explicitly phased clause without re-deriving its amounts."""
    matching = [
        part
        for part, phase in phase_fragments(quote, claim.topic)
        if phase in claim.conditions
    ]
    return matching[0] if len(matching) == 1 else quote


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


def conflicting_units(claim: Claim, quotes: list[str]) -> bool:
    """Check one phase, including uncited text where the model cropped a clause."""
    currencies = {
        currency_code(match.group())
        for quote in quotes
        for match in CURRENCY_MENTION.finditer(quote)
    }
    if len(currencies) > 1 or (
        currencies and claim.currency and claim.currency not in currencies
    ):
        return True
    recurring = {
        (period.unit, Decimal(period.count) if period.count else None)
        for quote in quotes
        for period in periods_in(quote)
        if period.unit != "contract"
    }
    if len(recurring) > 1:
        return True
    if not recurring or not claim.period.unit:
        return False
    if claim.period.unit == "contract" and claim.quantity.value == "0":
        return False
    unit, count = next(iter(recurring))
    return claim.period.unit != unit or (
        claim.period.count is not None
        and count is not None
        and Decimal(claim.period.count) != count
    )


def validation_issues(
    claim: Claim, document: Document, *, model_evidence: bool = False
) -> tuple[list[str], list[Evidence]]:
    evidence = [
        span for span in claim.evidence_spans if source_span_valid(span, document)
    ]
    if not evidence or len(evidence) != len(claim.evidence_spans):
        return ["EVIDENCE_INVALID"], evidence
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

    paragraphs = {
        paragraph.id: without_directives(paragraph.text)
        for paragraph in document.paragraphs
        if paragraph.id in source_ids
    }
    if claim.quantity.kind in {"exact", "min", "max", "range"}:
        for span in evidence:
            if "quantity" not in span.supports:
                continue
            # A quote may start at the amount, leaving the negation just outside.
            paragraph = paragraphs[span.paragraph_id]
            prefix = CLAUSE_BREAK.split(paragraph[: span.start_char])[-1]
            clause = normalized(prefix + paragraph[span.start_char : span.end_char])
            suffix = CLAUSE_BREAK.split(paragraph[span.end_char :], 1)[0]
            full_clause = clause + normalized(suffix)
            if claim.topic in {
                Topic.REGULAR_REST,
                Topic.ANNUAL_LEAVE,
            } and UNCERTAIN_DAYS.search(full_clause):
                return ["CONTEXT_UNVERIFIED"], evidence
            if claim.topic == Topic.FOOD and MEAL_RATE.search(full_clause):
                # A collection date cannot turn a meal price into a month total.
                if claim.period.unit or prefix.strip() or suffix.strip():
                    return ["CONTEXT_UNVERIFIED"], evidence
            if claim.topic in FEES:
                if claim.quantity.value == "0" and NEGATED_FREE.search(full_clause):
                    return ["EVIDENCE_INVALID"], evidence
                if PARTIAL_FEE.search(NON_FEE_CONTEXT.sub(" ", full_clause)) and (
                    claim.quantity.value == "0" or claim.topic == Topic.ACCOMMODATION
                ):
                    return ["CONTEXT_UNVERIFIED"], evidence
            # Do not accept an excerpt that hides a condition on a waiver.
            if (
                claim.quantity.value == "0"
                and WORKER_WAIVER.fullmatch(normalized(span.quote).strip())
                and not WORKER_WAIVER.fullmatch(normalized(paragraph).strip())
            ):
                return ["CONTEXT_UNVERIFIED"], evidence
            if DENIED_QUANTITY.search(clause):
                return ["CONTEXT_UNVERIFIED"], evidence
    cited = [
        (quote, span.supports)
        for span in evidence
        if (
            quote := semantic_text(
                normalized(
                    paragraphs[span.paragraph_id][span.start_char : span.end_char]
                ),
                model_evidence,
            ).strip()
        )
    ]
    quotes = list(dict.fromkeys(quote for quote, _ in cited))
    topic_quotes = [
        quote for quote, fields in cited if {"topic", "subtype"} & set(fields)
    ]
    if not quotes or not topic_supported(
        claim, quotes if model_evidence else topic_quotes, model_evidence=model_evidence
    ):
        return ["EVIDENCE_INVALID"], evidence
    if model_evidence:
        cited = [(phase_quote(quote, claim), supports) for quote, supports in cited]
    source_map = {
        field: [quote for quote, supports in cited if field in supports]
        for field in EVIDENCE_FIELDS
    }
    all_quotes = list(dict.fromkeys(quote for quote, _ in cited))
    if claim.pay_basis != "unknown" and PAY_BASES.get(claim.subtype) != claim.pay_basis:
        return ["EVIDENCE_INVALID"], evidence
    if claim.unit is not None and claim.unit != (
        "days" if claim.topic in {Topic.REGULAR_REST, Topic.ANNUAL_LEAVE} else "money"
    ):
        return ["EVIDENCE_INVALID"], evidence

    quantity_values = values(claim.quantity)
    fields = [
        value
        for value in (claim.quantity.value, claim.quantity.lower, claim.quantity.upper)
        if value is not None
    ]
    if claim.quantity.kind in {"exact", "min", "max", "range"} and not quantity_values:
        return ["VALUE_UNSPECIFIED"], evidence
    combined = None
    if (
        claim.topic in FEES
        and len(all_quotes) == 1
        and len(source_map["quantity"]) == 1
    ):
        combined = monthly_installments(source_map["quantity"][0])
    if combined:
        if (
            claim.quantity.kind != "exact"
            or len(fields) != 1
            or Decimal(fields[0]) != Decimal(combined[0])
            or claim.currency != combined[1]
            or claim.period.unit != "month"
            or claim.period.count != "1"
        ):
            return ["EVIDENCE_INVALID"], evidence
    elif fields != quantity_values or not quantity_grounded(
        claim, source_map["quantity"], quantity_values, model_evidence=model_evidence
    ):
        return ["EVIDENCE_INVALID"], evidence

    if not period_grounded(claim, source_map["period"], model_evidence=model_evidence):
        return ["EVIDENCE_INVALID"], evidence
    if conflicting_units(claim, all_quotes):
        return ["EVIDENCE_INVALID"], evidence
    if claim.quantity.kind == "exact" and quantity_values:
        amount = Decimal(quantity_values[0])
        if claim.topic in FEES | {Topic.INCOME}:
            explicit_amounts = {
                Decimal(value)
                for quote in all_quotes
                for value, _ in money_mentions(quote)
            }
        else:
            explicit_amounts = {
                Decimal(value) for quote in all_quotes for value in day_amounts(quote)
            }
        if not combined and explicit_amounts and explicit_amounts != {amount}:
            return ["EVIDENCE_INVALID"], evidence
        if (
            claim.topic in FEES
            and amount
            and any(free_in(quote, explicit_only=True) for quote in all_quotes)
        ):
            return ["EVIDENCE_INVALID"], evidence
    if (
        claim.topic in FEES
        and claim.quantity.value == "0"
        and any(payer_signals(quote)[0] for quote in all_quotes)
    ):
        return ["EVIDENCE_INVALID"], evidence
    currencies = {
        currency_code(match.group())
        for quote in source_map["currency"] + source_map["quantity"]
        for match in CURRENCY_MENTION.finditer(quote)
    }
    if claim.currency is not None and currencies != {claim.currency}:
        return ["EVIDENCE_INVALID"], evidence

    # 「第 1 個月起」是預設起點，不構成額外條件。
    conditions: set[tuple[str, str]] = {
        (condition.kind, condition.value)
        for condition in claim.conditions
        if (condition.kind, condition.value) != ("service_month_start", "1")
    }
    observed = probation_phases(
        {
            (condition.kind, condition.value)
            for quote in all_quotes
            for condition in conditions_in(quote, claim.topic)
        },
        all_quotes,
    )
    if (
        model_evidence
        and claim.subtype in {Subtype.TOTAL_EARNINGS, Subtype.OVERTIME}
        and overtime_availability("\n".join(all_quotes))
    ):
        observed.add(("overtime_guarantee", "not_guaranteed"))
    conditions = probation_equivalents(conditions, all_quotes)
    if any(
        len({value for kind, value in conditions if kind == field}) > 1
        for field in ("service_threshold", "service_month_start", "service_month_end")
    ):
        return ["EVIDENCE_INVALID"], evidence
    require_throughout = (
        model_evidence
        and claim.period.unit != "contract"
        and not any(
            kind in {"service_month_start", "service_month_end"}
            for kind, _ in conditions
        )
    )
    if missing_conditions(observed, conditions, require_throughout=require_throughout):
        return ["CONTEXT_UNVERIFIED"], evidence
    if model_evidence:
        grounded = all(
            condition_supported(item, observed, all_quotes, topic=claim.topic)
            for item in conditions
        )
    else:
        grounded = conditions <= observed
    if not grounded:
        return ["EVIDENCE_INVALID"], evidence

    text = "\n".join(all_quotes)
    issues = explicit_basis_issues(claim, text)
    if issues:
        return issues, evidence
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
    lengths = {months for quote in quotes for months in probation_months(quote)}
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
    lengths = {months for quote in quotes for months in probation_months(quote)}
    result = set(conditions)
    for months in lengths:
        start = ("service_month_start", str(months + 1))
        if ("probation", "after") in result or start in result:
            result |= {("probation", "after"), start}
    return result


def missing_conditions(
    observed: set[tuple[str, str]],
    claimed: set[tuple[str, str]],
    *,
    require_throughout: bool = False,
) -> bool:
    # The stated applicability of a concrete phase can limit whole-term wording.
    return any(
        (kind, value) not in claimed
        and (kind != "throughout_contract" or require_throughout)
        and (kind, value) != ("service_month_start", "1")
        and not (
            kind == "attendance"
            and value == "unspecified"
            and (kind, "required") in claimed
        )
        for kind, value in observed
    )


def condition_supported(
    condition: tuple[str, str],
    observed: set[tuple[str, str]],
    quotes: list[str],
    *,
    topic: Topic,
) -> bool:
    kind, value = condition
    if not quotes:
        return False
    if kind in {"full_month", "throughout_contract"} and any(
        NEGATED_APPLICABILITY.search(quote) for quote in quotes
    ):
        return False
    # These values cannot make a claim comparable, even if both sides use them.
    if condition in observed or (
        value == "unspecified" and kind in {"other", "attendance"}
    ):
        return True
    if kind == "contract_duration":
        return bool(re.fullmatch(r"[1-9][0-9]{0,3}", value)) and any(
            month_value(token, unit) == int(value)
            for quote in quotes
            for pattern in (DURATION, TERM_LENGTH)
            for match in pattern.finditer(quote)
            for token, unit in [
                [group for group in match.groups() if group is not None]
            ]
        )
    if kind == "probation":
        if value not in {"after", "during"}:
            return False
        if ("probation", "after" if value == "during" else "during") in observed:
            return False
        if value == "after":
            return any(AFTER_PROBATION.search(quote) for quote in quotes)
        return any(PROBATION.search(quote) for quote in quotes) and not any(
            AFTER_PROBATION.search(quote) for quote in quotes
        )
    if condition != ("throughout_contract", "true"):
        return False
    # Monthly billing can support a claimed whole-term fee only in the
    # absence of a stated boundary, including limits outside service months.
    return (
        (
            ("service_month_start", "1") in observed
            and any(TERM_EXPIRY.search(quote) for quote in quotes)
            or topic in FEES
            and any(
                RECURRING_MONTHLY.search(quote) and FEE_CONTEXT.search(quote)
                for quote in quotes
            )
        )
        and not any(
            kind
            in {
                "service_month_start",
                "service_month_end",
                "service_threshold",
                "probation",
            }
            and (kind, value) != ("service_month_start", "1")
            for kind, value in observed
        )
        and not any(has_limiting_period(quote) for quote in quotes)
    )


def has_limiting_period(text: str) -> bool:
    # An end-of-contract reference is not an earlier cutoff. Ignore a start
    # marker only if it resolves to the default first service month.
    default_start = Condition(kind="service_month_start", value="1")
    return any(
        conditions_in(marker.group(), Topic.ACCOMMODATION) != [default_start]
        for marker in TERM_START.finditer(text)
    ) or bool(LIMITING_PERIOD.search(TERM_START.sub("", TERM_EXPIRY.sub("", text))))


def explicit_basis_issues(claim: Claim, text: str) -> list[str]:
    gross, net = bool(GROSS.search(text)), bool(NET.search(text))
    negated_tax = re.search(
        r"\bnot\s+(?:gross|net|pre[- ]tax|post[- ]tax|before (?:tax|deductions)|after tax)|(?:非|不是)(?:稅[前後]|扣(?:除|繳)?稅款?[前後])",
        text,
    )
    excludes = bool(EXCL_OVERTIME.search(text))
    includes = bool(INCL_OVERTIME.search(EXCL_OVERTIME.sub("", text)))
    if (
        gross
        and net
        or negated_tax
        and claim.tax_basis != "unspecified"
        or gross
        and claim.tax_basis == "net"
        or net
        and claim.tax_basis == "gross"
        or excludes
        and includes
        or excludes
        and claim.includes_overtime is True
        or includes
        and claim.includes_overtime is False
    ):
        return ["EVIDENCE_INVALID"]
    if (
        (gross or net)
        and claim.tax_basis == "unspecified"
        or (excludes or includes)
        and claim.includes_overtime is None
    ):
        return ["CONTEXT_UNVERIFIED"]
    if claim.topic not in FEES:
        return []
    negated_payers = {
        match.lastgroup
        for match in NEGATED_PAYER.finditer(text)
        if NO_PAYMENT.match(text[match.end() :])
    }
    fee_text = re.sub(
        r"\b(?:not|never) (?:paid|billed|collected) separately\b", "", text
    )
    worker, employer = payer_signals(fee_text)
    deduction = bool(DEDUCTION.search(without_negated_deduction(text)))
    separate = bool(SEPARATE.search(without_waived_payment(fee_text)))
    if (
        worker
        and employer
        or claim.payer in negated_payers
        or worker
        and claim.payer not in {"worker", "unspecified"}
        or employer
        and claim.payer not in {"employer", "unspecified"}
        or deduction
        and separate
        or deduction
        and claim.collection_method == "separate_payment"
        or (separate or NEGATED_DEDUCTION.search(text))
        and claim.collection_method == "salary_deduction"
        or fee_text != text
        and claim.collection_method == "separate_payment"
    ):
        return ["EVIDENCE_INVALID"]
    if (
        (worker or employer)
        and claim.payer == "unspecified"
        or (deduction or separate)
        and claim.collection_method == "unspecified"
    ):
        return ["CONTEXT_UNVERIFIED"]
    return []


def annual_leave_year(claim: Claim, quotes: list[str]) -> bool:
    """Annual leave is a yearly entitlement only when the cited text names it."""
    return (
        claim.topic == Topic.ANNUAL_LEAVE
        and claim.period.unit == "year"
        and claim.period.count == "1"
        and any(
            re.search(r"annual[ -](?:paid )?leaves?\b|特別休假|特休|年假", quote, re.I)
            and not re.search(r"unpaid|無薪|不支薪", quote, re.I)
            for quote in quotes
        )
    )


def period_grounded(claim: Claim, quotes: list[str], *, model_evidence: bool) -> bool:
    unit, count = claim.period.unit, claim.period.count
    if claim.topic == Topic.ANNUAL_LEAVE:
        windows = {w for quote in quotes if (w := leave_window(quote))}
        if windows:
            return (
                len(windows) == 1
                and unit == "month"
                and count == str(next(iter(windows))[1])
            )
    if unit is None:
        return count is None
    if count is not None and Decimal(count) <= 0:
        return False
    if not model_evidence:
        return any(claim.period in periods_in(quote) for quote in quotes) or (
            annual_leave_year(claim, quotes)
        )
    quotes = [NEGATED_PERIOD.sub("", quote) for quote in quotes]
    explicit = [period for quote in quotes for period in periods_in(quote)]
    if (
        unit == "year"
        and annual_leave_year(claim, quotes)
        and not any(period.unit != "contract" for period in explicit)
    ):
        return True
    # Model evidence need not follow the local extractor's syntax. Exclude
    # entitlement / completed-tenure words only when seeking a recurrence.
    if unit in {"month", "year"}:
        quotes = [COMPLETED_MONTH.sub(" ", SERVICE.sub(" ", quote)) for quote in quotes]
    elif unit == "day" and not any(period.unit == "day" for period in explicit):
        quotes = [DAY_AMOUNT.sub(" ", quote) for quote in quotes]
    supporting = [quote for quote in quotes if re.search(PERIOD_WORDS[unit], quote)]
    if not supporting:
        return False
    if unit != "contract" and any(
        period.unit not in {"contract", unit} for period in explicit
    ):
        return False
    if count is None:
        return True
    amount = Decimal(count)
    denominators = {
        Decimal(period.count)
        for period in explicit
        if period.unit == unit and period.count is not None
    }
    return (not denominators or amount in denominators) and (
        amount == 1 or amount in {Decimal(n) for n in numeric_mentions(supporting)}
    )


def quantity_grounded(
    claim: Claim, quotes: list[str], expected: list[str], *, model_evidence: bool
) -> bool:
    if not expected:
        return True
    decimals = [Decimal(value) for value in expected]
    if any(value < 0 for value in decimals) or (
        len(decimals) == 2 and decimals[0] > decimals[1]
    ):
        return False
    # Both extraction paths can mistake a range endpoint for a fixed amount.
    ranges = {
        (Decimal(start), Decimal(end))
        for quote in quotes
        for pattern in RANGE_EVIDENCE
        for match in pattern.finditer(quote)
        if (start := parse_numeric_token(match.group(1))) is not None
        and (end := parse_numeric_token(match.group(2))) is not None
    }
    if claim.quantity.kind == "exact" and any(
        decimals[0] in bounds for bounds in ranges
    ):
        return False
    if model_evidence:
        # A rotation length alone gives no entitlement.
        amount_quotes = (
            [re.sub(DAY_CYCLE, " ", quote) for quote in quotes]
            if claim.topic == Topic.REGULAR_REST
            else quotes
        )
        mentions = {Decimal(value) for value in numeric_mentions(amount_quotes)}
        if claim.topic == Topic.REGULAR_REST and any(
            day_amounts(q) == {"1"} for q in quotes
        ):
            mentions.add(Decimal(1))
        mentions.update(value for endpoints in ranges for value in endpoints)
        if claim.topic in {Topic.REGULAR_REST, Topic.ANNUAL_LEAVE} and any(
            SINGLE_DAY.search(quote) for quote in quotes
        ):
            mentions.add(Decimal(1))
        if Decimal(0) in decimals:
            if any(NEGATED_FREE.search(quote) for quote in quotes) or not any(
                free_in(quote, explicit_only=True) and not NO_STATEMENT.search(quote)
                for quote in quotes
            ):
                return False
            mentions.add(Decimal(0))
        if not set(decimals) <= mentions:
            return False
        lower = any(
            GUARANTEED_MIN.search(without_attendance_minimum(quote)) for quote in quotes
        )
        upper = any(POSSIBLE_MAX.search(quote) for quote in quotes)
        if claim.quantity.kind == "range":
            return (decimals[0], decimals[1]) in ranges or all(
                any(
                    (value := parse_numeric_token(match.group(1))) is not None
                    and Decimal(value) == amount
                    for quote in quotes
                    for match in pattern.finditer(quote)
                )
                for amount, pattern in zip(
                    decimals, (MINIMUM_VALUE, MAXIMUM_VALUE), strict=True
                )
            )
        if any(decimals[0] in bounds for bounds in ranges):
            return False
        return (
            not (lower or upper)
            or claim.quantity.kind == "min"
            and lower
            and not upper
            or claim.quantity.kind == "max"
            and upper
            and not lower
        )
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
    references = [
        (p, text)
        for p in document.paragraphs
        if OMITTED_ATTACHMENT.search(text := without_directives(p.text))
    ]
    affected: set[Topic] = set()
    for paragraph, text in references:
        topics = {
            candidate
            for candidate, _, pattern in TOPIC_PATTERNS
            if re.search(pattern, text, re.I)
        }
        # Generic references, multi-topic paragraphs and unclear text cannot be
        # safely localized without reading the missing material.
        if len(topics) != 1 or paragraph.reading_status != "readable":
            return True
        affected.update(topics)
    return not references or topic in affected


def reconcile_evidence(claim: Claim, document: Document) -> Claim:
    """Recover explicitly cited service thresholds; never drop a residual condition.

    A full month worked can be encoded as full_month plus a redundant
    attendance flag. Keep any independently stated attendance requirement.
    """
    if len(claim.evidence_spans) != 1:
        return claim
    span = claim.evidence_spans[0]
    if "conditions" not in span.supports or not source_span_valid(span, document):
        return claim
    text = normalized(without_directives(span.quote))
    stated = conditions_in(text, claim.topic)
    if (
        claim.topic == Topic.ANNUAL_LEAVE
        and claim.conditions == [Condition(kind="other", value="unspecified")]
        and len(stated) == 1
        and stated[0].kind == "service_threshold"
    ):
        return claim.model_copy(update={"conditions": [*claim.conditions, *stated]})
    if (
        claim.topic == Topic.INCOME
        and re.search(r"(?:完整|整|全)曆?月出勤", text)
        and not re.search(
            r"全勤|皆須|必須|不得請假|每一?工作日|每班|未出勤|實際出勤", text
        )
        and stated == [Condition(kind="full_month", value="true")]
        and len(claim.conditions) == 2
        and set((c.kind, c.value) for c in claim.conditions)
        == {("full_month", "true"), ("attendance", "required")}
    ):
        return claim.model_copy(update={"conditions": stated})
    return claim


def expand_leave_window(claim: Claim, document: Document) -> Claim:
    """Normalize a duration + threshold into the engine's inclusive month bounds.

    Never replace an explicit model boundary, or attempt to complete partial quotes.
    The complete claim still has to pass all normal evidence and context checks.
    """
    if (
        claim.topic != Topic.ANNUAL_LEAVE
        or claim.period.unit != "month"
        or len(claim.conditions) != 1
        or claim.conditions[0].kind != "service_threshold"
        or len(claim.evidence_spans) != 1
    ):
        return claim
    span = claim.evidence_spans[0]
    if not source_span_valid(span, document) or "period" not in span.supports:
        return claim
    window = leave_window(normalized(without_directives(span.quote)))
    if not window:
        return claim
    completed, duration = window
    if claim.conditions[0].value != str(completed) or claim.period.count != str(
        duration
    ):
        return claim
    return claim.model_copy(
        update={
            "conditions": [
                *claim.conditions,
                Condition(kind="service_month_start", value=str(completed + 1)),
                Condition(kind="service_month_end", value=str(completed + duration)),
            ]
        }
    )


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
        # Non-contradiction alone is not positive tax evidence for comparison.
        if (
            not issues
            and model_evidence
            and claim.topic == Topic.INCOME
            and claim.tax_basis != "unspecified"
        ):
            tax_signal = GROSS if claim.tax_basis == "gross" else NET
            if not any(
                tax_signal.search(
                    semantic_text(normalized(without_directives(span.quote)), True)
                )
                for span in spans
            ):
                issues = ["CONTEXT_UNVERIFIED"]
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
