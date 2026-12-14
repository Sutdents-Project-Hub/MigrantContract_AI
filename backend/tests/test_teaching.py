"""Independent engineering checks using fictional clauses, not official text."""

import pytest

from app.engine import analyze
from app.ingest import ingest_pair
from app.leave_table import read_band
from app.local_extract import extract_local
from app.models import Status, Topic
from app.situations import billing_context
from app.text_rules import monthly_installments
from tests.test_engine import request_for, run_local

A = "Annual leave:\n1. Eight days for service of one year or more but less than two years.\n2. Ten days for service of two years or more but less than three years."
C = "特別休假：\n一、一年以上二年未滿者，七日。\n二、二年以上三年未滿者，十日。"


@pytest.mark.parametrize("mode", ["local", "fixture_replay"])
def test_table_pairs_each_row_and_cites_heading(mode):
    req = request_for(A, C, Topic.ANNUAL_LEAVE)
    docs = ingest_pair(req)
    result = analyze(req, docs, extract_local(req, docs), mode=mode)
    assert [u.status for u in result.units] == [
        Status.COMPARABLE_DIFFERENCE,
        Status.CONSISTENT,
    ]
    assert result.units[0].calculation.result == "-1"
    assert "第 13 至 24 個月" in result.units[0].questions_zh[0]
    assert "months 13–24" in result.units[0].questions_en[0]
    assert [u.contract_claim_ids for u in result.units] == [["C02-1"], ["C03-1"]]
    assert [
        (u.segments[0].start_month, u.segments[0].end_month) for u in result.units
    ] == [(13, 25), (25, 37)]
    assert {s.paragraph_id for s in result.units[0].evidence_spans} == {
        "A01",
        "A02",
        "C01",
        "C02",
    }
    for claim in result.claims:
        for e in claim.evidence_spans:
            original = next(d for d in docs if d.id == claim.document_id)
            paragraph = next(p for p in original.paragraphs if p.id == e.paragraph_id)
            assert e.quote == paragraph.text[e.start_char : e.end_char]


@pytest.mark.parametrize(
    "row",
    [
        "三年以上一年未滿者，兩日。",
        "二年以上三年未滿者，七日，限全勤。",
        "四年以上四年未滿者，十三日。",
        "One day for service of two years or more but less than one year.",
        "9 days for service of 1 year or more but less than 2 years, if eligible.",
    ],
)
def test_invalid_or_qualified_band(row):
    assert read_band(row) is None


@pytest.mark.parametrize(
    "title", ["Unpaid annual leave:", "Sick leave:", "Annual leave:\nEnd of table.", ""]
)
def test_requires_adjacent_paid_header(title):
    result = run_local(
        request_for(A.replace("Annual leave:", title), C, Topic.ANNUAL_LEAVE)
    )
    assert not any(u.calculation or u.status == Status.CONSISTENT for u in result.units)


def test_unreadable_and_overlapping_bands():
    for edited in (C.replace("七日", "□日"), C.replace("二年以上", "一年以上")):
        u = run_local(request_for(A, edited, Topic.ANNUAL_LEAVE)).units[0]
        assert u.calculation is None and u.status != Status.CONSISTENT


def test_spelled_out_currency_and_signed_delta():
    a = "Monthly gross base pay is thirty-two thousand five hundred Taiwan dollars."
    c = "每月稅前底薪為33,700元新臺幣。"
    u = run_local(request_for(a, c, Topic.INCOME)).units[0]
    assert u.calculation.currency == "TWD" and u.calculation.result == "1200"
    for altered in (
        a.replace("Taiwan dollars", "dollars"),
        a.replace("gross", "net"),
        a.replace("is", "is not"),
    ):
        assert (
            run_local(request_for(altered, c, Topic.INCOME)).units[0].calculation
            is None
        )


def test_upper_limit_is_not_a_charge():
    u = run_local(
        request_for(
            "Board and lodging not to exceed TWD 2890 per month.",
            "膳宿費每月新臺幣3400元。",
            Topic.ACCOMMODATION,
        )
    ).units[0]
    assert u.calculation is None and u.status != Status.CONSISTENT


@pytest.mark.parametrize(
    "other",
    [
        "TWD 75 or TWD 80",
        "TWD 75 and USD 80",
        "TWD 75 and TWD 80 plus a refund",
        "TWD 80",
        "TWD 75 and TWD 80 and TWD 90",
    ],
)
def test_not_two_same_month_payments(other):
    assert monthly_installments("Two instalments each month: " + other) is None


def test_recompute_two_fees_and_reject_false_model_sum():
    req = request_for(
        "Meal fee in two installments each month: NT$210 and NT$240.",
        "膳費按月繳交，五日繳新臺幣 210 元，二十日再繳新臺幣 230 元，兩期皆抵同一曆月膳費。",
        Topic.FOOD,
    )
    assert run_local(req).units[0].calculation.result == "-10"
    docs = ingest_pair(req)
    extraction = extract_local(req, docs)
    extraction.claims[0].quantity.value = "210"
    u = analyze(req, docs, extraction, mode="fixture_replay").units[0]
    assert u.status == Status.INSUFFICIENT_OR_UNCERTAIN and u.calculation is None


def test_employer_promise_is_not_a_price():
    text = "The company covers the entire bed charge throughout the contract if you use the dorm."
    c = "使用員工宿舍者，本人每月繳住宿費新臺幣1450元。"
    u = run_local(request_for(text, c, Topic.ACCOMMODATION)).units[0]
    assert u.reason_codes == ["PAYER_DIFF"] and u.calculation is None
    for changed in ("part of the", "not the", "the estimated"):
        assert (
            run_local(
                request_for(text.replace("the entire", changed), c, Topic.ACCOMMODATION)
            )
            .units[0]
            .status
            != Status.COMPARABLE_DIFFERENCE
        )


def test_annotated_probation_length_is_material():
    def contexts(duration):
        req = request_for(
            "If you use the shared dorm during the five-week probation, rent is TWD 1520 monthly.",
            f"試用期間為{duration}週，試用期間使用合住宿舍者每月住宿費為新臺幣1670元。",
            Topic.ACCOMMODATION,
        )
        return [billing_context(c) for c in extract_local(req, ingest_pair(req)).claims]

    assert contexts("五") == [("dorm", "probation-weeks", "5")] * 2
    left, right = contexts("六")
    assert left != right


@pytest.mark.parametrize("change", ["day shift", "night shift", "morning shift"])
def test_different_shifts_do_not_match(change):
    u = run_local(
        request_for(
            f"Monthly meal fee for {change} is NTD 500.",
            "晚班每月餐費新臺幣500元。",
            Topic.FOOD,
        )
    ).units[0]
    assert u.status != Status.CONSISTENT and u.calculation is None


def test_only_inherit_topic_within_fee_clause():
    req = request_for(
        "Rent is NT$900 monthly throughout the contract.",
        "宿舍繳款：首兩個服務月每月另付新臺幣 900 元；自第三服務月起每月另付新臺幣 1,200 元。",
        Topic.ACCOMMODATION,
    )
    r = run_local(req)
    assert r.units[0].segments[-1].calculation.result == "300"
    req.documents[1].text = req.documents[1].text.replace("；", "。\n")
    assert not any(c.quantity.value == "1200" for c in run_local(req).claims)


def test_year_labels_must_not_shift_the_leave_to_another_year():
    a = "Annual leave in the fifth year of service: 17 days."
    c = "年資第五年，特別休假十六日。"
    u = run_local(request_for(a, c, Topic.ANNUAL_LEAVE)).units[0]
    assert u.calculation.result == "-1" and u.segments[0].start_month == 49
    u = run_local(request_for(a, c.replace("第五", "第六"), Topic.ANNUAL_LEAVE)).units[
        0
    ]
    assert u.calculation is None and u.status == Status.NOT_DIRECTLY_COMPARABLE


@pytest.mark.parametrize(
    "label", ["exclusive of overtime", "no overtime included", "excluding overtime pay"]
)
def test_form_salary_scope(label):
    a = f"Gross base wages per month ({label}) | TWD 35420"
    c = "稅前月基本工資為新臺幣35520元，不含加班費。"
    assert (
        run_local(request_for(a, c, Topic.INCOME)).units[0].calculation.result == "100"
    )
    u = run_local(request_for(a, c.replace("不含", "含"), Topic.INCOME)).units[0]
    assert u.calculation is None and u.status == Status.NOT_DIRECTLY_COMPARABLE


def test_form_pay_per_day_is_not_per_month():
    u = run_local(
        request_for(
            "Gross basic pay TWD 34000 per month.",
            "按日給付稅前基本工資新臺幣1600元。",
            Topic.INCOME,
        )
    ).units[0]
    assert u.reason_codes == ["PERIOD_MISMATCH"] and u.calculation is None


@pytest.mark.parametrize("duration", ["three", "six"])
def test_incompatible_probation_does_not_trigger_a_calculation(duration):
    a = f"If you use the shared dorm during the {duration}-week probation, rent is TWD 1520 monthly."
    c = "試用期間為五週，試用期間使用合住宿舍者每月住宿費為新臺幣1670元。"
    unit = run_local(request_for(a, c, Topic.ACCOMMODATION)).units[0]
    assert unit.calculation is None and unit.status != Status.CONSISTENT


@pytest.mark.parametrize("mode", ["local", "fixture_replay"])
@pytest.mark.parametrize(
    ("ad", "contract", "topic"),
    [
        (
            "Monthly meal fee: NT$1,200 to 1,500, subject to change.",
            "每月伙食費新臺幣1,400元。",
            Topic.FOOD,
        ),
        (
            "Monthly housing charge between TWD 800 and 900.",
            "住宿費每月新臺幣750元。",
            Topic.ACCOMMODATION,
        ),
        (
            "Monthly rent: roughly TWD 950.",
            "每月房租新臺幣900元。",
            Topic.ACCOMMODATION,
        ),
        ("About twelve days of annual leave.", "每年特休八日。", Topic.ANNUAL_LEAVE),
        ("Eight to ten days of annual leave.", "每年特休八日。", Topic.ANNUAL_LEAVE),
        (
            "Monthly meal deduction: NT$850.",
            "每月伙食費扣薪約新臺幣八百元。",
            Topic.FOOD,
        ),
    ],
)
def test_endpoints_and_estimates_are_not_fixed_values(ad, contract, topic, mode):
    req = request_for(ad, contract, topic)
    docs = ingest_pair(req)
    result = analyze(req, docs, extract_local(req, docs), mode=mode)
    assert len(result.units) == 1
    unit = result.units[0]
    assert unit.status in {
        Status.NOT_DIRECTLY_COMPARABLE,
        Status.INSUFFICIENT_OR_UNCERTAIN,
    }
    assert not unit.calculation and not any(s.calculation for s in unit.segments)


@pytest.mark.parametrize(
    ("ad", "contract", "topic", "reason"),
    [
        (
            "Basic wage before tax NT$210 per hour.",
            "每月稅前底薪新臺幣31500元。",
            Topic.INCOME,
            "PERIOD_MISMATCH",
        ),
        (
            "Meal fee: TWD 35 per meal.",
            "伙食費每月新臺幣900元。",
            Topic.FOOD,
            "PERIOD_MISMATCH",
        ),
        (
            "Housing payroll deduction: TWD 900/month.",
            "住宿費每月扣薪新臺幣900元。",
            Topic.ACCOMMODATION,
            "MATCH",
        ),
        (
            "Two rostered days off every week.",
            "每月排休八日。",
            Topic.REGULAR_REST,
            "PERIOD_MISMATCH",
        ),
        (
            "Annual leave (2 years completed): 9 days.",
            "工作滿一年特休九天。",
            Topic.ANNUAL_LEAVE,
            "CONDITION_MISMATCH",
        ),
    ],
)
def test_rate_and_service_words(ad, contract, topic, reason):
    unit = run_local(request_for(ad, contract, topic)).units[0]
    assert reason in unit.reason_codes
    assert unit.calculation is None
