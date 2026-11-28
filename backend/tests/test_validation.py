"""Synthetic engineering fixtures; no human gold or live model inference."""

import pytest

from app.engine import analyze
from app.ingest import ingest_pair
from app.local_extract import extract_local
from app.models import Condition, Evidence, Quantity, Status, Topic
from app.validation import validation_issues
from tests.test_engine import GROSS, request_for, run_local


@pytest.mark.parametrize("currency", ["NTD", "TWD", "USD"])
def test_suffix_currency_is_grounded(currency):
    text = f"Gross base salary 34,000 {currency} per full working month, excluding overtime."
    result = run_local(request_for(text, text, Topic.INCOME))
    assert result.units[0].status == Status.CONSISTENT
    assert {c.currency for c in result.claims} == {
        "TWD" if currency == "NTD" else currency
    }


def test_archived_p01_exact_synthetic_sources_and_field_spans():
    # Tiny reconstruction of the original synthetic dev P01, not a new model run.
    ad = "Factory A offers a guaranteed gross base salary of TWD 34,000 per full month. Overtime is paid separately."
    contract = "每月基本工資為新臺幣 34,000 元，為扣除前金額。加班費另行計算。"
    request = request_for(ad, contract, Topic.INCOME)
    documents = ingest_pair(request)
    extraction = extract_local(request, documents)
    for claim, first_end, next_start in zip(
        extraction.claims, [77, 27], [78, 27], strict=True
    ):
        paragraph = documents[0 if claim.document_id == "A" else 1].paragraphs[0]
        claim.evidence_spans = [
            Evidence(
                document_id=claim.document_id,
                paragraph_id=paragraph.id,
                start_char=0,
                end_char=first_end,
                quote=paragraph.text[:first_end],
                supports=[
                    "topic",
                    "subtype",
                    "quantity",
                    "currency",
                    "unit",
                    "period",
                    "pay_basis",
                    "tax_basis",
                    "modality",
                    "payer",
                    "conditions",
                ],
            ),
            Evidence(
                document_id=claim.document_id,
                paragraph_id=paragraph.id,
                start_char=next_start,
                end_char=len(paragraph.text),
                quote=paragraph.text[next_start:],
                supports=["includes_overtime"],
            ),
        ]
        claim.includes_overtime = False
    extraction.claims[
        0
    ].payer = "employer"  # Actual archived model value; not used for income comparison.
    result = analyze(request, documents, extraction, mode="fixture_replay")
    assert len(result.claims) == 2
    assert result.units[0].reason_codes == ["CONDITION_MISMATCH"]
    assert result.units[0].status == Status.NOT_DIRECTLY_COMPARABLE
    assert result.units[0].calculation is None


def test_model_semantic_field_aliases_do_not_require_local_clause_grammar():
    text = "Basic remuneration is TWD 34000 per whole calendar month, prior to any withholding, without overtime pay."
    request = request_for(text, text, Topic.INCOME)
    documents = ingest_pair(request)
    canonical = request_for(GROSS, GROSS, Topic.INCOME)
    extraction = extract_local(canonical, ingest_pair(canonical))
    for claim, document in zip(extraction.claims, documents, strict=True):
        claim.evidence_spans[0].quote = text
        claim.evidence_spans[0].end_char = len(text)
    result = analyze(request, documents, extraction, mode="fixture_replay")
    assert result.units[0].status == Status.CONSISTENT
    assert len(result.claims) == 2
    assert validation_issues(extraction.claims[0], documents[0])[0] == [
        "EVIDENCE_INVALID"
    ]


@pytest.mark.parametrize(
    "tamper",
    [
        "gross_without_evidence",
        "opposite_tax",
        "quantity",
        "currency",
        "currency_conflict",
        "unit",
        "overtime",
        "conditions",
        "unsupported_field",
    ],
)
def test_model_sensitive_fields_fail_closed(tamper):
    text = GROSS
    if tamper == "gross_without_evidence":
        text = text.replace("Gross ", "")
    if tamper == "currency_conflict":
        text = text.replace("NTD 34,000", "USD 34,000 TWD")
    request = request_for(text, text, Topic.INCOME)
    documents = ingest_pair(request)
    extraction = extract_local(request, documents)
    claim = extraction.claims[0]
    if tamper in {"gross_without_evidence", "opposite_tax"}:
        claim.tax_basis = "gross" if tamper == "gross_without_evidence" else "net"
    elif tamper == "quantity":
        claim.quantity = Quantity(kind="exact", value="99999")
    elif tamper == "currency":
        claim.currency = "USD"
    elif tamper == "currency_conflict":
        claim.currency = "USD"
    elif tamper == "unit":
        claim.unit = "hours"
    elif tamper == "overtime":
        claim.includes_overtime = True
    elif tamper == "conditions":
        claim.conditions.append(Condition(kind="probation", value="after"))
    else:
        claim.evidence_spans[0].supports.remove("tax_basis")
    result = analyze(request, documents, extraction, mode="fixture_replay")
    assert result.units[0].status == Status.INSUFFICIENT_OR_UNCERTAIN
    assert "EVIDENCE_INVALID" in result.units[0].reason_codes
    assert result.units[0].calculation is None


@pytest.mark.parametrize(
    "text",
    [
        "Housing is not free.",
        "Housing is not covered by employer.",
        "Housing fee is not waived.",
    ],
)
def test_negated_free_is_never_zero(text):
    result = run_local(request_for(text, "住宿免費。", Topic.ACCOMMODATION))
    assert result.units[0].status == Status.INSUFFICIENT_OR_UNCERTAIN
    assert not any(
        c.document_id == "A" and c.quantity.value == "0" for c in result.claims
    )


def test_employer_coverage_without_charge_is_free_but_stated_cost_keeps_payer():
    result = run_local(
        request_for(
            "Housing is covered by employer.", "住宿免收。", Topic.ACCOMMODATION
        )
    )
    assert result.units[0].status == Status.CONSISTENT
    result = run_local(
        request_for(
            "Housing costs TWD 2000 per month, company covers.",
            "住宿每月 TWD 2000，乙方自行支付。",
            Topic.ACCOMMODATION,
        )
    )
    assert result.units[0].status == Status.COMPARABLE_DIFFERENCE
    assert result.units[0].reason_codes == ["PAYER_DIFF"]
    assert result.units[0].calculation is None


def test_payment_field_paraphrase_and_unsupported_assumption():
    text = "Accommodation fee TWD 2000 per month, employee pays, billed independently."
    request = request_for(text, text, Topic.ACCOMMODATION)
    documents = ingest_pair(request)
    extraction = extract_local(request, documents)
    for claim in extraction.claims:
        claim.collection_method = "separate_payment"
    assert (
        analyze(request, documents, extraction, mode="fixture_replay").units[0].status
        == Status.CONSISTENT
    )
    request = request_for(
        "Accommodation fee TWD 2000 per month.",
        "住宿每月 TWD 2000。",
        Topic.ACCOMMODATION,
    )
    documents = ingest_pair(request)
    extraction = extract_local(request, documents)
    extraction.claims[0].payer = "employer"
    assert (
        analyze(request, documents, extraction, mode="fixture_replay").units[0].status
        == Status.INSUFFICIENT_OR_UNCERTAIN
    )


def test_missing_reference_only_localizes_unambiguous_topic():
    request = request_for(
        "Accommodation TWD 1500 per month, deducted from pay.\nAnnual leave per attachment.",
        "住宿費每月 TWD 1500，由受僱人另付。\n特休依附件計算。",
        Topic.ACCOMMODATION,
    )
    request.topics.append(Topic.ANNUAL_LEAVE)
    result = run_local(request)
    assert result.units[0].status == Status.COMPARABLE_DIFFERENCE
    assert result.units[0].reason_codes == ["COLLECTION_METHOD_DIFF"]
    assert result.units[1].status == Status.INSUFFICIENT_OR_UNCERTAIN
    assert "SOURCE_INCOMPLETE" in result.units[1].reason_codes
    request.documents[1].missing_attachment = True
    assert all(
        unit.status == Status.INSUFFICIENT_OR_UNCERTAIN
        for unit in run_local(request).units
    )
    request.documents[1].missing_attachment = False
    request.documents[1].text += "\n其他事項依附件。"
    assert all(
        unit.status == Status.INSUFFICIENT_OR_UNCERTAIN
        for unit in run_local(request).units
    )


def test_range_cannot_be_invented_from_fee_and_phase_numbers():
    request = request_for(
        "Accommodation TWD 2000 per month for first three months.",
        "住宿前三月每月 TWD 2000。",
        Topic.ACCOMMODATION,
    )
    documents = ingest_pair(request)
    extraction = extract_local(request, documents)
    extraction.claims[0].quantity = Quantity(kind="range", lower="3", upper="2000")
    result = analyze(request, documents, extraction, mode="fixture_replay")
    assert result.units[0].status == Status.INSUFFICIENT_OR_UNCERTAIN
    assert "EVIDENCE_INVALID" in result.units[0].reason_codes


def test_p02_complete_working_month_and_pre_deduction_vocabulary():
    unit = run_local(
        request_for(
            "Gross base salary is TWD 34000 per full working month, excluding overtime.",
            "基本工資每月 34,000 NTD，為扣款前金額，按完整工作月計，加班費另計。",
            Topic.INCOME,
        )
    ).units[0]
    assert unit.status == Status.CONSISTENT


@pytest.mark.parametrize(
    "text",
    [
        "Gross base salary TWD 34000 per month, not before deductions.",
        "Gross base salary TWD 34000 per month, net pay.",
        "Gross base salary TWD 34000 per month, excluding overtime but including overtime.",
        "Accommodation TWD 2000 per month, employer pays and worker pays.",
    ],
)
def test_contradictory_sensitive_context_does_not_match(text):
    topic = Topic.ACCOMMODATION if text.startswith("Accommodation") else Topic.INCOME
    result = run_local(request_for(text, text, topic))
    assert result.units[0].status == Status.INSUFFICIENT_OR_UNCERTAIN
    assert result.units[0].calculation is None


def test_no_worker_charge_with_explicit_employer_payer_is_supported():
    text = "住宿由甲方負擔，乙方無須負擔。"
    result = run_local(request_for(text, text, Topic.ACCOMMODATION))
    assert result.units[0].status == Status.CONSISTENT
    assert all(c.payer == "employer" and c.quantity.value == "0" for c in result.claims)
