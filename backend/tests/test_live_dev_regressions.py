"""Regressions found by the 2026-11-30 live synthetic-dev run; fictional text only.

Each case reproduces a wording pattern where a correct model claim was rejected by
the evidence checks. No human gold or live inference is involved here.
"""

import pytest

from app.engine import context_issues
from app.ingest import ingest_pair
from app.local_extract import (
    collection_in,
    extract_local,
    payer_in,
    periods_in,
    quantity_in,
)
from app.models import Condition, Evidence, Period, Status, Topic
from app.text_rules import money_mentions
from app.validation import validation_issues
from tests.test_engine import request_for, run_local


def test_sentence_final_period_after_amount_is_still_money():
    assert money_mentions("Base salary is TWD 35,000.") == [("35000", "TWD")]
    assert money_mentions("Base salary is TWD 35.5") == [("35.5", "TWD")]


@pytest.mark.parametrize(
    ("text", "topic", "value"),
    [
        ("Each seven-day cycle includes one fixed rest day.", Topic.REGULAR_REST, "1"),
        ("One rest day is guaranteed per week.", Topic.REGULAR_REST, "1"),
        ("每七日週期固定提供一日例假。", Topic.REGULAR_REST, "1"),
        ("每月安排四日休息。", Topic.REGULAR_REST, "4"),
        (
            "Seven paid annual leave days are granted after one year.",
            Topic.ANNUAL_LEAVE,
            "7",
        ),
        (
            "Paid annual leave is seven days after one year of service.",
            Topic.ANNUAL_LEAVE,
            "7",
        ),
    ],
)
def test_day_counts_written_as_words(text, topic, value):
    quantity, _ = quantity_in(text, topic)
    assert quantity.kind == "exact" and quantity.value == value


def test_every_worded_period_is_a_candidate():
    assert Period(unit="day", count="7") in periods_in(
        "each seven-day cycle includes one fixed rest day."
    )
    assert Period(unit="month", count="1") in periods_in(
        "每一完整工作月之扣除前基本工資為新臺幣 34,000 元。"
    )
    found = periods_in("每月安排四日休息，未指定每七日週期。")
    assert Period(unit="month", count="1") in found


def test_negated_deduction_is_not_a_salary_deduction():
    text = "住宿費每月新臺幣 1,800 元，由受僱人另行支付，不自薪資扣除。"
    assert collection_in(text) == "separate_payment"
    assert payer_in(text) == "worker"
    assert collection_in("The fee is not deducted from wages; paid separately.") == (
        "separate_payment"
    )
    assert payer_in("Food is paid separately by the worker.") == "worker"


def test_installment_paragraph_is_split_and_compared():
    ad = "Accommodation is free for the full contract period."
    contract = (
        "第 1 至第 3 個月住宿免費。自第 4 個月起，每月自薪資扣除新臺幣 2,000 元住宿費。"
    )
    result = run_local(request_for(ad, contract, Topic.ACCOMMODATION))
    assert result.units[0].status == Status.COMPARABLE_DIFFERENCE


def _model_like(request, adjust):
    documents = ingest_pair(request)
    extraction = extract_local(request, documents)
    for claim in extraction.claims:
        adjust(claim, documents[0 if claim.document_id == "A" else 1])
    return documents, extraction


def test_review_status_support_span_does_not_invalidate_claim():
    text = "Gross base salary: TWD 34,000 per full month, excluding overtime."
    request = request_for(text, text, Topic.INCOME)

    def add_review_span(claim, document):
        paragraph = document.paragraphs[0]
        claim.evidence_spans.append(
            Evidence(
                document_id=claim.document_id,
                paragraph_id=paragraph.id,
                start_char=0,
                end_char=len(paragraph.text),
                quote=paragraph.text,
                supports=["condition_review_status", "reading_status"],
            )
        )

    documents, extraction = _model_like(request, add_review_span)
    issues, _ = validation_issues(
        extraction.claims[0], documents[0], model_evidence=True
    )
    assert issues == []
    # 不在原文的引文仍然整條拒絕。
    extraction.claims[0].evidence_spans[-1].quote = "Invented sentence."
    issues, _ = validation_issues(
        extraction.claims[0], documents[0], model_evidence=True
    )
    assert issues == ["EVIDENCE_INVALID"]


def test_separately_paid_fee_may_name_worker_but_employer_text_blocks_it():
    contract = "餐宿合計每月另付新臺幣 2,500 元，未拆分伙食與住宿金額。"
    request = request_for(contract, contract, Topic.ACCOMMODATION)

    def worker(claim, _document):
        claim.payer = "worker"

    documents, extraction = _model_like(request, worker)
    assert (
        validation_issues(extraction.claims[1], documents[1], model_evidence=True)[0]
        == []
    )
    employer = "餐宿合計每月由雇主另付新臺幣 2,500 元。"
    request = request_for(employer, employer, Topic.ACCOMMODATION)
    documents, extraction = _model_like(request, worker)
    assert validation_issues(extraction.claims[1], documents[1], model_evidence=True)[
        0
    ] == ["EVIDENCE_INVALID"]


def test_probation_length_and_after_probation_mean_month_four_onward():
    contract = (
        "試用期為三個月。試用期滿後，每一完整工作月扣除前基本工資為新臺幣 34,000 元。"
    )
    request = request_for(contract, contract, Topic.INCOME)
    documents = ingest_pair(request)
    paragraph = documents[1].paragraphs[0]
    extraction = extract_local(request, documents)
    claim = next(c for c in extraction.claims if c.document_id == "C")
    split = paragraph.text.index("試用期滿後")
    claim.evidence_spans = [
        Evidence(
            document_id="C",
            paragraph_id=paragraph.id,
            start_char=0,
            end_char=split,
            quote=paragraph.text[:split],
            supports=["conditions"],
        ),
        Evidence(
            document_id="C",
            paragraph_id=paragraph.id,
            start_char=split,
            end_char=len(paragraph.text),
            quote=paragraph.text[split:],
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
                "conditions",
            ],
        ),
    ]
    claim.period = Period(unit="month", count="1")
    claim.includes_overtime = None
    claim.conditions = [
        Condition(kind="probation", value="after"),
        Condition(kind="service_month_start", value="4"),
        Condition(kind="full_month", value="true"),
    ]
    assert validation_issues(claim, documents[1], model_evidence=True)[0] == []
    # 「試用期滿後」與「第 4 個月起」是同一分界，兩種寫法都接受。
    claim.conditions = [
        Condition(kind="probation", value="after"),
        Condition(kind="full_month", value="true"),
    ]
    assert validation_issues(claim, documents[1], model_evidence=True)[0] == []
    claim.conditions = [Condition(kind="service_month_start", value="5")]
    assert validation_issues(claim, documents[1], model_evidence=True)[0] != []


def test_base_salary_without_overtime_wording_matches_explicit_exclusion():
    ad = "Gross base salary: TWD 36,000 per full month."
    contract = "完整工作月稅前基本工資為新臺幣 33,000 元，不含加班費。"
    result = run_local(request_for(ad, contract, Topic.INCOME))
    assert result.units[0].status == Status.COMPARABLE_DIFFERENCE
    total = "Total gross earnings may reach TWD 45,000 per month including overtime."
    result = run_local(request_for(total, contract, Topic.INCOME))
    assert result.units[0].status == Status.NOT_DIRECTLY_COMPARABLE


def test_non_quantitative_mention_does_not_block_topic():
    ad = "Gross base salary: TWD 36,000 per full month."
    contract = "完整工作月稅前基本工資為新臺幣 33,000 元。"
    request = request_for(ad, contract, Topic.INCOME)
    model_claims = extract_local(request, ingest_pair(request)).claims
    mention = request_for(ad, "未保證總收入。", Topic.INCOME)
    local = [
        c
        for c in extract_local(mention, ingest_pair(mention)).claims
        if c.document_id == "C"
    ]
    assert local and local[0].quantity.kind == "unknown" and not local[0].conditions
    _, uncovered = context_issues(model_claims, local, {Topic.INCOME})
    assert uncovered == set()
    stated = request_for(ad, "月總收入最高新臺幣 45,000 元。", Topic.INCOME)
    local = [
        c
        for c in extract_local(stated, ingest_pair(stated)).claims
        if c.document_id == "C"
    ]
    _, uncovered = context_issues(model_claims, local, {Topic.INCOME})
    assert uncovered == {Topic.INCOME}
