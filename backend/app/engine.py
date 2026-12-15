from collections import Counter
from collections.abc import Iterable
from decimal import Decimal
from itertools import pairwise
from uuid import uuid4

from .local_extract import (
    CONDITIONAL_FORMULA,
    conditions_in,
    contract_duration,
    extract_local,
    probation_definition,
)
from .models import (
    Basis,
    Calculation,
    Claim,
    CompareRequest,
    CompareResponse,
    ComparisonUnit,
    Condition,
    Document,
    Evidence,
    Extraction,
    Mode,
    Segment,
    Status,
    Subtype,
    Topic,
)
from .render import explain
from .situations import (
    different_rate_units,
    different_shifts,
    dorm_payer_conflict,
    same_billing_context,
    same_event,
)
from .text_rules import normalized, without_directives
from .validation import (
    conflicting_units,
    expand_leave_window,
    explicit_basis_issues,
    has_limiting_period,
    missing_conditions,
    phase_fragments,
    probation_equivalents,
    probation_phases,
    reconcile_evidence,
    review_issues,
    validate_extraction,
)

RULES_VERSION = "p0.9.0"
UNCERTAIN = Status.INSUFFICIENT_OR_UNCERTAIN
INCOMPARABLE = Status.NOT_DIRECTLY_COMPARABLE
DIFFERENCE = Status.COMPARABLE_DIFFERENCE
MATCH = Status.CONSISTENT
ONE_SIDE = Status.ONE_SIDED
TEMPORAL = {
    "service_month_start",
    "service_month_end",
    "throughout_contract",
    "contract_duration",
}
FEES = {Topic.ACCOMMODATION, Topic.FOOD}
UNKNOWN_DETAILS = {
    "SOURCE_INCOMPLETE",
    "READING_UNCERTAIN",
    "VALUE_UNSPECIFIED",
    "EVIDENCE_INVALID",
    "MODEL_ABSTAIN",
    "CONTEXT_UNVERIFIED",
    "CURRENCY_UNKNOWN_OR_MISMATCH",
    "COVERAGE_GAP",
    "AMBIGUOUS_ALIGNMENT",
}


def unique[T](items: Iterable[T]) -> list[T]:
    return list(dict.fromkeys(items))


def dedupe_evidence(spans: Iterable[Evidence]) -> list[Evidence]:
    return list(
        {
            (span.document_id, span.paragraph_id, span.start_char, span.end_char): span
            for span in spans
        }.values()
    )


def decimal_string(value: Decimal) -> str:
    return format(value, "f")


def is_free(claim: Claim) -> bool:
    return (
        claim.topic in FEES
        and claim.quantity.kind == "exact"
        and claim.quantity.value is not None
        and (Decimal(claim.quantity.value) == 0)
    )


def basis_fields(claim: Claim) -> Basis:
    return Basis.model_validate(
        {field: getattr(claim, field) for field in Basis.model_fields}
    )


def comparable(
    ad: Claim,
    contract: Claim,
    formula_claims: set[str],
) -> tuple[Status, list[str], Calculation | None]:
    if Subtype.UNKNOWN in {ad.subtype, contract.subtype}:
        return UNCERTAIN, ["VALUE_UNSPECIFIED"], None
    if ad.subtype != contract.subtype:
        reason = (
            "COMBINED_FEE"
            if Subtype.COMBINED in {ad.subtype, contract.subtype}
            else "PAY_BASIS_MISMATCH"
        )
        return INCOMPARABLE, [reason], None
    if ad.unit is None or contract.unit is None:
        return UNCERTAIN, ["VALUE_UNSPECIFIED"], None
    if ad.unit != contract.unit:
        return INCOMPARABLE, ["UNIT_MISMATCH"], None
    if ad.pay_basis != contract.pay_basis:
        return INCOMPARABLE, ["PAY_BASIS_MISMATCH"], None
    if dorm_payer_conflict(ad, contract):
        return DIFFERENCE, ["PAYER_DIFF"], None
    if any(
        claim.quantity.kind == "text"
        or (
            claim.subtype == Subtype.TOTAL_EARNINGS
            and claim.quantity.kind == "unknown"
            and claim.claim_id in formula_claims
        )
        for claim in (ad, contract)
    ):
        return INCOMPARABLE, ["MODALITY_MISMATCH"], None
    if "unknown" in {ad.quantity.kind, contract.quantity.kind}:
        return UNCERTAIN, ["VALUE_UNSPECIFIED"], None
    if ad.tax_basis != contract.tax_basis:
        return INCOMPARABLE, ["TAX_BASIS_MISMATCH"], None
    if ad.topic == Topic.INCOME and ad.tax_basis == "unspecified":
        return UNCERTAIN, ["VALUE_UNSPECIFIED"], None
    # 基本薪本身不含加班；只有一側明示「含加班」才是不同基礎，未提及與明示不含相容。
    overtime = {ad.includes_overtime, contract.includes_overtime}
    if (
        ad.topic == Topic.INCOME
        and len(overtime) > 1
        and not (ad.subtype == Subtype.BASE_SALARY and overtime == {None, False})
    ):
        return INCOMPARABLE, ["PAY_BASIS_MISMATCH"], None
    ad_context = {
        (item.kind, item.value) for item in ad.conditions if item.kind not in TEMPORAL
    }
    contract_context = {
        (item.kind, item.value)
        for item in contract.conditions
        if item.kind not in TEMPORAL
    }
    if (
        ad_context != contract_context
        or ad.topic == Topic.FOOD
        and different_shifts(ad, contract)
        or any(
            kind in {"probation", "other"} or value == "unspecified"
            for kind, value in ad_context | contract_context
        )
        and not same_billing_context(ad, contract, ad_context)
    ):
        return INCOMPARABLE, ["CONDITION_MISMATCH"], None
    free = is_free(ad) or is_free(contract)
    if free and any(c.payer == "employer" and not is_free(c) for c in (ad, contract)):
        # An employer's own expense does not establish a charge to the worker.
        return INCOMPARABLE, ["PAY_BASIS_MISMATCH"], None
    if (
        ad.unit == "money"
        and ad.currency
        and contract.currency
        and ad.currency != contract.currency
    ):
        return INCOMPARABLE, ["CURRENCY_UNKNOWN_OR_MISMATCH"], None
    if not free and ad.unit == "money" and (not ad.currency or not contract.currency):
        return UNCERTAIN, ["CURRENCY_UNKNOWN_OR_MISMATCH"], None
    if not free and different_rate_units(ad, contract):
        return INCOMPARABLE, ["PERIOD_MISMATCH"], None
    if (
        not free
        and not same_event(ad, contract)
        and (
            ad.period.unit is None
            or contract.period.unit is None
            or ad.period.count is None
            or contract.period.count is None
        )
    ):
        return UNCERTAIN, ["VALUE_UNSPECIFIED"], None
    if (
        not any(
            is_free(claim) and claim.period.unit == "contract"
            for claim in (ad, contract)
        )
        and ad.period.unit is not None
        and contract.period.unit is not None
        and (
            ad.period.unit != contract.period.unit
            or (
                ad.period.count is not None
                and contract.period.count is not None
                and Decimal(ad.period.count) != Decimal(contract.period.count)
            )
        )
    ):
        return INCOMPARABLE, ["PERIOD_MISMATCH"], None
    if ad.quantity.kind == "min" and contract.quantity.kind == "exact":
        if (
            free
            or ad.modality != "guaranteed_min"
            or contract.modality != "fixed"
            or (ad.quantity.lower is None or contract.quantity.value is None)
        ):
            return INCOMPARABLE, ["MODALITY_MISMATCH"], None
        ad_value, contract_value = (
            Decimal(ad.quantity.lower),
            Decimal(contract.quantity.value),
        )
        delta = contract_value - ad_value
        if delta < 0 or (delta == 0 and ad.quantity.lower_inclusive is False):
            return (
                DIFFERENCE,
                ["GUARANTEE_SHORTFALL"],
                calculate(ad, contract, ad_value, contract_value, "minimum_shortfall"),
            )
        return MATCH, ["MATCH"], None
    if not (
        ad.quantity.kind == contract.quantity.kind == "exact"
        and ad.modality == contract.modality == "fixed"
        and ad.quantity.value is not None
        and contract.quantity.value is not None
    ):
        return INCOMPARABLE, ["MODALITY_MISMATCH"], None

    a, c = Decimal(ad.quantity.value), Decimal(contract.quantity.value)
    reasons = []
    calculation = None
    if a != c:
        reasons.append("FREE_VS_CHARGE" if free else "QUANTITY_DIFF")
        if not free or (
            ad.currency
            and ad.currency == contract.currency
            and ad.period.unit is not None
            and ad.period.count is not None
            and ad.period == contract.period
        ):
            calculation = calculate(ad, contract, a, c, "subtract")
    if ad.topic in FEES and a != 0 and c != 0:
        if (
            ad.collection_method != "unspecified"
            and contract.collection_method != "unspecified"
            and (ad.collection_method != contract.collection_method)
        ):
            reasons.append("COLLECTION_METHOD_DIFF")
        if (
            ad.payer != "unspecified"
            and contract.payer != "unspecified"
            and ad.payer != contract.payer
        ):
            reasons.append("PAYER_DIFF")
        if not reasons and (
            ad.collection_method != contract.collection_method
            or ad.payer != contract.payer
        ):
            return UNCERTAIN, ["VALUE_UNSPECIFIED"], None
    return (DIFFERENCE, reasons, calculation) if reasons else (MATCH, ["MATCH"], None)


def calculate(
    ad: Claim,
    contract: Claim,
    left: Decimal,
    right: Decimal,
    operation: str,
) -> Calculation:
    return Calculation(
        operation="minimum_shortfall"
        if operation == "minimum_shortfall"
        else "subtract",
        operands=[decimal_string(right), decimal_string(left)],
        result=decimal_string(right - left),
        label="contract_minus_advertisement",
        currency=ad.currency,
        unit=ad.unit or "",
        assumptions=[
            item
            for item in [
                "per_meal"
                if ad.topic == Topic.FOOD and ad.period.unit is None
                else ad.period.unit,
                ad.tax_basis,
                ad.pay_basis,
            ]
            if item
        ],
    )


def interval(claim: Claim, duration: int | None) -> tuple[int, int | None]:
    start = 1
    end = duration + 1 if duration else None
    for condition in claim.conditions:
        if condition.kind == "service_month_start" and condition.value.isdigit():
            start = max(start, int(condition.value))
        if condition.kind == "service_month_end" and condition.value.isdigit():
            exclusive_end = int(condition.value) + 1
            end = min(end, exclusive_end) if end else exclusive_end
    return start, end


def explicit_interval(claim: Claim) -> bool:
    return any(item.kind in TEMPORAL for item in claim.conditions)


def overlaps(period: tuple[int, int | None], month: int) -> bool:
    start, end = period
    return month >= start and (end is None or month < end)


def signature(claim: Claim) -> str:
    basis = basis_fields(claim)
    basis.conditions = sorted(
        (item for item in basis.conditions if item.kind not in TEMPORAL),
        key=lambda item: (item.kind, item.value),
    )
    return basis.model_dump_json(exclude={"claim_id", "document_id"})


def segment_compare(
    ad: Claim,
    contracts: list[Claim],
    duration: int | None,
    checked: dict[str, tuple[list[str], list[Evidence]]],
    common_issues: list[str],
    formula_claims: set[str],
) -> list[Segment]:
    ad_start, ad_end = interval(ad, duration)
    boundaries = {ad_start}
    if ad_end is not None:
        boundaries.add(ad_end)
    contract_intervals = [
        (candidate, interval(candidate, duration)) for candidate in contracts
    ]
    for _candidate, (contract_start, contract_end) in contract_intervals:
        boundaries.update(
            value
            for value in [contract_start, contract_end]
            if value and overlaps((ad_start, ad_end), value)
        )
    if ad_end is not None and ad_end <= ad_start:
        return []
    ordered: list[int | None] = [*sorted(boundaries)]
    if ad_end is None:
        ordered.append(None)
    segments: list[Segment] = []
    for start, end in pairwise(ordered):
        if start is None:
            continue
        candidates = [
            candidate
            for candidate, coverage in contract_intervals
            if overlaps(coverage, start)
        ]
        reasons = unique(
            [
                *common_issues,
                *checked[ad.claim_id][0],
                *(
                    reason
                    for claim in candidates
                    for reason in checked[claim.claim_id][0]
                ),
            ]
        )
        evidence = dedupe_evidence(
            span for claim in [ad, *candidates] for span in checked[claim.claim_id][1]
        )
        calculation = None
        if reasons:
            status = UNCERTAIN
        elif not candidates:
            status, reasons = INCOMPARABLE, ["COVERAGE_GAP"]
        elif len({signature(claim) for claim in candidates}) != 1:
            status, reasons = UNCERTAIN, ["AMBIGUOUS_ALIGNMENT"]
        elif ad.topic == Topic.ANNUAL_LEAVE and any(
            interval(ad, None) != interval(c, None) for c in candidates
        ):
            # A leave grant covers its entire service band, not a prorated overlap.
            status, reasons = INCOMPARABLE, ["COVERAGE_GAP"]
        elif (
            not explicit_interval(ad)
            and any(explicit_interval(claim) for claim in candidates)
        ) or (
            explicit_interval(ad)
            and not all(explicit_interval(claim) for claim in candidates)
            and any(
                item.kind in {"service_month_start", "service_month_end"}
                for item in ad.conditions
            )
        ):
            status, reasons = INCOMPARABLE, ["COVERAGE_GAP"]
        else:
            status, reasons, calculation = comparable(ad, candidates[0], formula_claims)
        segments.append(
            Segment(
                start_month=start,
                end_month=end,
                status=status,
                reason_codes=reasons,
                evidence_spans=evidence,
                calculation=calculation,
            )
        )
    return segments


def related(ad: Claim, candidates: list[Claim]) -> list[Claim]:
    exact = [
        claim
        for claim in candidates
        if claim.topic == ad.topic and claim.subtype == ad.subtype
    ]
    if exact:
        return exact
    if ad.topic == Topic.INCOME:
        priority = (
            [Subtype.BASE_SALARY, Subtype.OVERTIME]
            if ad.subtype == Subtype.TOTAL_EARNINGS
            else [Subtype.TOTAL_EARNINGS]
            if ad.subtype == Subtype.BASE_SALARY
            else [Subtype.UNKNOWN]
        )
        for subtype in priority:
            if matches := [
                claim
                for claim in candidates
                if claim.topic == ad.topic and claim.subtype == subtype
            ]:
                return matches
        return [
            claim
            for claim in candidates
            if claim.topic == ad.topic
            and (ad.subtype == Subtype.UNKNOWN or claim.subtype == Subtype.UNKNOWN)
        ]
    if ad.topic in FEES:
        return [
            claim
            for claim in candidates
            if claim.topic in FEES
            and (
                claim.subtype == Subtype.COMBINED
                or ad.subtype == Subtype.COMBINED
                or (
                    claim.topic == ad.topic
                    and Subtype.UNKNOWN in {claim.subtype, ad.subtype}
                )
            )
        ]
    return [claim for claim in candidates if claim.topic == ad.topic]


def same_clause(left: Evidence, right: Evidence) -> bool:
    if left.document_id != right.document_id or left.paragraph_id != right.paragraph_id:
        return False
    start = max(left.start_char, right.start_char)
    end = min(left.end_char, right.end_char)
    return start < end and (
        left.quote[start - left.start_char : end - left.start_char]
        == right.quote[start - right.start_char : end - right.start_char]
    )


def uncited_text(source: Evidence, citations: list[Evidence]) -> Iterable[str]:
    cursor = source.start_char
    for citation in sorted(citations, key=lambda span: span.start_char):
        if same_clause(source, citation):
            if cursor < citation.start_char:
                yield source.quote[
                    cursor - source.start_char : citation.start_char - source.start_char
                ]
            cursor = max(cursor, citation.end_char)
    if cursor < source.end_char:
        yield source.quote[cursor - source.start_char :]


def context_issues(
    claims: list[Claim],
    local_checks: list[Claim],
    topics: set[Topic],
) -> tuple[set[str], set[Topic]]:
    # The local grammar can identify explicit clauses that the model omitted.
    # It has no authority to replace the model's extracted quantities.
    incomplete_claims: set[str] = set()
    uncovered_topics: set[Topic] = set()
    for local in local_checks:
        if local.subtype == Subtype.UNKNOWN or local.topic not in topics:
            continue
        matches = [
            claim
            for claim in claims
            if claim.document_id == local.document_id
            and (
                claim.topic == local.topic
                or claim.subtype == local.subtype == Subtype.COMBINED
            )
            and any(
                {"topic", "subtype", "quantity"}.intersection(span.supports)
                and same_clause(local.evidence_spans[0], span)
                for span in claim.evidence_spans
            )
        ]
        if not matches:
            # 沒有數值也沒有條件的提及（如「未保證總收入」）不是可核對的條款。
            if local.quantity.kind != "unknown" or local.conditions:
                uncovered_topics.add(local.topic)
            continue

        phases = [
            phase
            for _, phase in phase_fragments(
                normalized(local.evidence_spans[0].quote), local.topic
            )
        ]
        if any(
            not any(phase in candidate.conditions for candidate in matches)
            for phase in phases
        ):
            uncovered_topics.add(local.topic)

        def covers(candidate: Claim) -> bool:
            quotes = [normalized(span.quote) for span in candidate.evidence_spans]
            omitted = [
                normalized(text)
                for source in local.evidence_spans
                for text in uncited_text(source, candidate.evidence_spans)
            ]
            recognized = probation_phases(
                {
                    (condition.kind, condition.value)
                    for text in omitted
                    for condition in conditions_in(text, local.topic)
                },
                quotes,
            )
            extracted = probation_equivalents(
                {
                    (condition.kind, condition.value)
                    for condition in candidate.conditions
                },
                quotes,
            )
            return not (
                missing_conditions(recognized, extracted)
                or not phases
                and conflicting_units(candidate, omitted)
                or ("throughout_contract", "true") in extracted
                and any(has_limiting_period(text) for text in omitted)
                or explicit_basis_issues(candidate, "\n".join(omitted))
            )

        # 同段分期條款有多條主張；只要其中一條完整涵蓋本機辨識的條件即可。
        if not any(covers(candidate) for candidate in matches):
            incomplete_claims.update(candidate.claim_id for candidate in matches)
    return incomplete_claims, uncovered_topics


def resolve_service_phases(
    claims: list[Claim],
    documents: list[Document],
    checked: dict[str, tuple[list[str], list[Evidence]]],
) -> list[Claim]:
    definitions = {
        document.id: probation_definition(document) for document in documents
    }
    resolved: list[Claim] = []
    for claim in claims:
        definition = definitions.get(claim.document_id)
        phases = [
            condition for condition in claim.conditions if condition.kind == "probation"
        ]
        if (
            not definition
            or len(phases) != 1
            or phases[0].value not in {"during", "after"}
        ):
            resolved.append(claim)
            continue
        duration, term_quotes = definition
        phase = phases[0]
        boundary = (
            Condition(kind="service_month_end", value=str(duration))
            if phase.value == "during"
            else (Condition(kind="service_month_start", value=str(duration + 1)))
        )
        problems, old_evidence = checked[claim.claim_id]
        evidence = dedupe_evidence([*old_evidence, *term_quotes])
        checked[claim.claim_id] = (problems, evidence)
        resolved.append(
            claim.model_copy(
                update={
                    "conditions": [
                        condition
                        for condition in claim.conditions
                        if condition != phase
                    ]
                    + [boundary],
                    "evidence_spans": evidence,
                }
            )
        )
    return resolved


def analyze(
    request: CompareRequest,
    documents: list[Document],
    extraction: Extraction,
    *,
    mode: Mode = "local",
    model_id: str | None = None,
    prompt_version: str | None = None,
) -> CompareResponse:
    all_topics = set(request.topics)
    sources = {doc.id: doc for doc in documents}
    extraction = extraction.model_copy(
        update={
            "claims": [
                expand_leave_window(
                    reconcile_evidence(claim, sources[claim.document_id])
                    if mode != "local"
                    else claim,
                    sources[claim.document_id],
                )
                for claim in extraction.claims
                if claim.topic in all_topics
                or claim.subtype == Subtype.COMBINED
                and Topic.FOOD in all_topics
            ],
        }
    )
    checked, validated = validate_extraction(
        extraction, documents, model_evidence=mode != "local"
    )
    topics_missing: set[Topic] = set()
    if mode != "local":
        context_missing, topics_missing = context_issues(
            extraction.claims, extract_local(request, documents).claims, all_topics
        )
        for claim_id in context_missing:
            reasons, evidence = checked[claim_id]
            checked[claim_id] = (unique([*reasons, "CONTEXT_UNVERIFIED"]), evidence)
        validated = [
            claim for claim in validated if claim.claim_id not in context_missing
        ]
    available = set(checked)
    claims = []
    for claim in extraction.claims:
        if claim.claim_id in available:
            claims.append(claim)
            available.remove(claim.claim_id)
    trusted_text = {
        (document.id, paragraph.id): without_directives(paragraph.text)
        for document in documents
        for paragraph in document.paragraphs
    }
    formula_claims = {
        claim.claim_id
        for claim in claims
        if claim.subtype == Subtype.TOTAL_EARNINGS
        and claim.quantity.kind == "unknown"
        and any(
            CONDITIONAL_FORMULA.search(
                trusted_text[span.document_id, span.paragraph_id][
                    span.start_char : span.end_char
                ]
            )
            for span in checked[claim.claim_id][1]
        )
    }
    claims = resolve_service_phases(claims, documents, checked)
    normalized = {claim.claim_id: claim for claim in claims}
    validated = [
        claim.model_copy(
            update={
                "conditions": normalized[claim.claim_id].conditions,
                "evidence_spans": normalized[claim.claim_id].evidence_spans,
            }
        )
        for claim in validated
    ]
    ads = [claim for claim in claims if claim.document_id == "A"]
    contracts = [claim for claim in claims if claim.document_id == "C"]
    issues = {
        topic: unique(
            reason
            for doc in documents
            for reason in review_issues(extraction, doc, topic)
        )
        for topic in request.topics
    }
    for topic in topics_missing:
        issues[topic].append("CONTEXT_UNVERIFIED")
    duration = contract_duration(documents)
    units: list[ComparisonUnit] = []
    consumed_contracts: set[str] = set()

    def add(topic: Topic, ad: Claim | None, candidates: list[Claim]) -> None:
        subtype = (
            ad.subtype
            if ad
            else candidates[0].subtype
            if candidates
            else Subtype.UNKNOWN
        )
        reasons = issues[topic]
        spans = dedupe_evidence(
            span
            for claim in [*([ad] if ad else []), *candidates]
            for span in checked[claim.claim_id][1]
        )
        segments: list[Segment] = []
        calculation = None
        if ad and candidates:
            segments = segment_compare(
                ad, candidates, duration, checked, reasons, formula_claims
            )
            status = next(
                (
                    status
                    for status in [DIFFERENCE, UNCERTAIN, INCOMPARABLE, ONE_SIDE, MATCH]
                    if any(segment.status == status for segment in segments)
                ),
                INCOMPARABLE,
            )
            reasons = (
                unique(
                    segment_reason
                    for seg in segments
                    for segment_reason in seg.reason_codes
                    if (seg.reason_codes != ["MATCH"] or status == MATCH)
                )
                if segments
                else ["COVERAGE_GAP"]
            )
            if len(segments) == 1:
                calculation = segments[0].calculation
        elif ad or candidates:
            single = ad if ad else candidates[0]
            reasons = unique([*reasons, *checked[single.claim_id][0]])
            if not reasons and single.quantity.kind == "unknown":
                reasons = ["VALUE_UNSPECIFIED"]
            status = UNCERTAIN if reasons else ONE_SIDE
            reasons = reasons or ["ONLY_ADVERTISEMENT" if ad else "ONLY_CONTRACT"]
        else:
            status, reasons = UNCERTAIN, reasons or ["BOTH_NOT_STATED"]
        en, zh, questions_en, questions_zh = explain(
            topic, subtype, status, reasons, segments
        )
        validated_ids = {claim.claim_id for claim in validated}
        units.append(
            ComparisonUnit(
                unit_id=f"U{len(units) + 1:02d}",
                topic=topic,
                subtype=subtype,
                anchor_claim_id=ad.claim_id if ad else None,
                contract_claim_ids=[claim.claim_id for claim in candidates],
                status=status,
                reason_codes=reasons,
                evidence_spans=spans,
                basis={
                    "advertisement": [basis_fields(ad)]
                    if ad and ad.claim_id in validated_ids
                    else [],
                    "contract": [
                        basis_fields(claim)
                        for claim in candidates
                        if claim.claim_id in validated_ids
                    ],
                },
                segments=segments
                if len(segments) > 1
                or (
                    segments
                    and (
                        segments[0].start_month != 1
                        or segments[0].end_month is not None
                    )
                )
                else [],
                calculation=calculation,
                uncertainties=[
                    reason for reason in reasons if reason in UNKNOWN_DETAILS
                ],
                explanation_en=en,
                explanation_zh=zh,
                questions_en=questions_en,
                questions_zh=questions_zh,
            )
        )

    for topic in request.topics:
        for ad in ads:
            if ad.topic != topic and not (
                topic == Topic.FOOD
                and Topic.ACCOMMODATION not in all_topics
                and ad.subtype == Subtype.COMBINED
            ):
                continue
            candidates = related(ad, contracts)
            # A service table can have several rows on both sides. Keep
            # unrelated bounds out of the evidence and leave them unconsumed.
            if ad.topic == Topic.ANNUAL_LEAVE and explicit_interval(ad):
                lo, hi = interval(ad, duration)
                relevant = [
                    c
                    for c in candidates
                    if overlaps(interval(c, duration), lo)
                    or overlaps((lo, hi), interval(c, duration)[0])
                ]
                if relevant:
                    candidates = relevant
            consumed_contracts.update(claim.claim_id for claim in candidates)
            add(topic, ad, candidates)
    for claim in contracts:
        topic = claim.topic
        if (
            topic not in all_topics
            and claim.subtype == Subtype.COMBINED
            and Topic.FOOD in all_topics
        ):
            topic = Topic.FOOD
        if topic in all_topics and claim.claim_id not in consumed_contracts:
            add(topic, None, [claim])
    covered = {unit.topic for unit in units}
    if any(unit.subtype == Subtype.COMBINED for unit in units):
        covered.update(FEES)
    for topic in request.topics:
        if topic not in covered:
            add(topic, None, [])
    units.sort(key=lambda unit: request.topics.index(unit.topic))
    units = [
        unit.model_copy(update={"unit_id": f"U{index:02d}"})
        for index, unit in enumerate(units, 1)
    ]
    counts = Counter(unit.status for unit in units)
    warnings = unique(
        reason for topic_reasons in issues.values() for reason in topic_reasons
    )
    ad_date, contract_date = (document.document_date for document in documents)
    if ad_date and contract_date and ad_date != contract_date:
        warnings.append("DOCUMENT_DATES_DIFFER")
    return CompareResponse(
        run_id=str(uuid4()),
        mode=mode,
        model_id=model_id,
        prompt_version=prompt_version,
        rules_version=RULES_VERSION,
        documents=documents,
        claims=validated,
        units=units,
        summary_counts={status: counts[status] for status in Status},
        warnings=warnings,
        subtotal=subtotal(validated, units, warnings, all_topics),
    )


def subtotal(
    claims: list[Claim],
    units: list[ComparisonUnit],
    warnings: list[str],
    selected: set[Topic],
) -> Calculation | None:
    if warnings or not {Topic.INCOME, *FEES} <= selected:
        return None
    if any(
        unit.topic in {Topic.INCOME, *FEES} and unit.status == UNCERTAIN
        for unit in units
    ):
        return None
    salary = [
        claim
        for claim in claims
        if claim.document_id == "C" and claim.subtype == Subtype.BASE_SALARY
    ]
    if len(salary) != 1:
        return None
    base = salary[0]
    if not (
        base.currency
        and base.tax_basis == "gross"
        and base.quantity.kind == "exact"
        and base.modality == "fixed"
        and base.quantity.value is not None
        and base.period.unit == "month"
        and base.period.count == "1"
        and {item.kind for item in base.conditions}
        <= {"full_month", "throughout_contract"}
    ):
        return None
    deductions = [
        claim
        for claim in claims
        if claim.document_id == "C"
        and claim.topic in FEES
        and claim.collection_method == "salary_deduction"
    ]
    if not deductions or len({claim.subtype for claim in deductions}) != len(
        deductions
    ):
        return None
    if (
        Subtype.COMBINED in {claim.subtype for claim in deductions}
        and len(deductions) > 1
    ):
        return None
    amounts = []
    for claim in deductions:
        if (
            claim.quantity.kind != "exact"
            or claim.modality != "fixed"
            or claim.quantity.value is None
            or claim.currency != base.currency
            or claim.period != base.period
            or claim.payer != "worker"
            or {item.kind for item in claim.conditions} - {"throughout_contract"}
        ):
            return None
        amounts.append(Decimal(claim.quantity.value))
    result = Decimal(base.quantity.value) - sum(amounts)
    if result < 0:
        return None
    return Calculation(
        operation="specified_deductions",
        operands=[base.quantity.value, *(decimal_string(amount) for amount in amounts)],
        result=decimal_string(result),
        label="subtotal_after_itemized_deductions",
        currency=base.currency,
        unit="money",
        assumptions=["contract_gross_base_monthly", "explicit_salary_deductions_only"],
    )
