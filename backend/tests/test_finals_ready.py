"""AI-written synthetic engineering cases. Replay uses local claims, no inference."""

import pytest

from app.engine import analyze
from app.ingest import ingest_pair
from app.local_extract import extract_local
from app.models import Period, Status, Topic
from tests.test_engine import request_for


@pytest.fixture(params=["local", "fixture_replay"])
def compare(request):
    def run(ad, contract, topic):
        req = request_for(ad, contract, topic)
        docs = ingest_pair(req)
        result = analyze(req, docs, extract_local(req, docs), mode=request.param)
        assert result.rules_version == "p0.9.1"
        for unit in result.units:
            for span in unit.evidence_spans:
                doc = docs[0 if span.document_id == "A" else 1]
                p = next(p for p in doc.paragraphs if p.id == span.paragraph_id)
                assert span.quote == p.text[span.start_char : span.end_char]
        return result.units

    return run


def assert_no_comparison(unit):
    assert unit.status in {
        Status.INSUFFICIENT_OR_UNCERTAIN,
        Status.NOT_DIRECTLY_COMPARABLE,
    }
    assert unit.calculation is None
    assert not any(s.calculation for s in unit.segments)


def test_week_does_not_define_seven_day_cycle_start(compare):
    (unit,) = compare(
        "Rest: 2 days per week.", "每七日有二日固定休息日。", Topic.REGULAR_REST
    )
    (ad,) = unit.basis["advertisement"]
    assert ad.period == Period(unit="week", count="1") and ad.quantity.value == "2"
    assert unit.reason_codes == ["PERIOD_MISMATCH"]
    assert_no_comparison(unit)


@pytest.mark.parametrize(
    "ad",
    [
        "Rest: 2 days per week.",
        "Rest days: 2 per week.",
        "Guaranteed two days off a week.",
        "Two guaranteed rest days each week.",
        "At least two days off each week.",
    ],
)
def test_weekly_rest_quantity(compare, ad):
    (unit,) = compare(ad, "每週保證休假一日。", Topic.REGULAR_REST)
    assert unit.status == Status.COMPARABLE_DIFFERENCE
    assert unit.calculation.result == "-1"


@pytest.mark.parametrize(
    "ad",
    [
        "Rest: 2 days per week, not guaranteed.",
        "Up to two rest days per week.",
        "Rest: 1–2 days per week.",
        "Rest: 2 days per week or per month.",
    ],
)
def test_uncertain_days_are_not_fixed(compare, ad):
    (unit,) = compare(ad, "週休二日。", Topic.REGULAR_REST)
    assert_no_comparison(unit)


RENT = "使用員工宿舍者，本人每月繳住宿費新臺幣1450元。"
PAID = "住宿費每月新臺幣1500元，由勞工自付。"


def test_payer_and_residence_condition(compare):
    ad = "Workers who use the dorm pay TWD 1,450 per month."
    (unit,) = compare(ad, RENT, Topic.ACCOMMODATION)
    assert unit.status == Status.CONSISTENT
    assert unit.basis["advertisement"][0].payer == "worker"
    (other,) = compare(ad, PAID, Topic.ACCOMMODATION)
    assert_no_comparison(other)
    full = "The company covers the full dormitory fee throughout the contract if you use the dorm."
    (conflict,) = compare(full, RENT, Topic.ACCOMMODATION)
    assert conflict.reason_codes == ["PAYER_DIFF"] and conflict.calculation is None


def test_waiver_is_not_a_price_paid_by_employer(compare):
    free = "Workers pay no housing fee."
    (unit,) = compare(free, "住宿費全免。", Topic.ACCOMMODATION)
    assert unit.status == Status.CONSISTENT
    (paid,) = compare(free, PAID, Topic.ACCOMMODATION)
    assert paid.reason_codes == ["FREE_VS_CHARGE"] and paid.calculation is None
    (employer,) = compare(free, "公司每月支付住宿費新臺幣1500元。", Topic.ACCOMMODATION)
    assert_no_comparison(employer)


@pytest.mark.parametrize(
    "ad",
    [
        "Housing is partly covered by the employer.",
        "Housing fees are waived in part.",
        "Housing is not fully waived.",
        "Workers pay no housing fee until July.",
        "The company subsidizes housing by TWD 800 monthly.",
        "住宿費每月新臺幣800元由雇主部分補助。",
    ],
)
def test_limited_waiver_or_subsidy_is_not_zero_or_rent(compare, ad):
    (unit,) = compare(ad, PAID, Topic.ACCOMMODATION)
    assert_no_comparison(unit)


@pytest.mark.parametrize(
    "ad",
    [
        "Meal fee: TWD 36/meal.",
        "TWD 36 per meal.",
        "Each meal costs TWD 36.",
    ],
)
def test_single_meal_has_its_own_denominator(compare, ad):
    (unit,) = compare(ad, "每餐新臺幣40元。", Topic.FOOD)
    assert unit.status == Status.COMPARABLE_DIFFERENCE
    assert unit.calculation.result == "4" and "per_meal" in unit.calculation.assumptions
    (monthly,) = compare(ad, "每月伙食費新臺幣900元。", Topic.FOOD)
    assert monthly.reason_codes == ["PERIOD_MISMATCH"]
    assert_no_comparison(monthly)


@pytest.mark.parametrize(
    "ad",
    [
        "Meal fee: TWD 40 per meal, deducted monthly.",
        "Meal fee: TWD 40 per meal, collected each month.",
        "Meal fee: TWD 40 a meal, deducted monthly.",
        "Food fee: TWD 40 per ordered meal, deducted monthly.",
        "伙食費一餐新臺幣40元，每月扣薪。",
        "伙食費每餐新臺幣40元，每月扣薪。",
    ],
)
def test_monthly_settlement_does_not_make_a_monthly_price(compare, ad):
    (unit,) = compare(ad, "每月伙食費新臺幣900元。", Topic.FOOD)
    assert_no_comparison(unit)


def test_service_bands_keep_their_own_evidence(compare):
    first, second = compare(
        "Eight days of paid annual leave for service of one year or more but less than two years.\n"
        "In the third service year, annual leave is ten days.",
        "任職滿一年未滿二年，特休七天。\n第三個服務年度，特別休假十日。",
        Topic.ANNUAL_LEAVE,
    )
    assert first.calculation.result == "-1" and second.status == Status.CONSISTENT
    assert [
        (u.segments[0].start_month, u.segments[0].end_month) for u in (first, second)
    ] == [(13, 25), (25, 37)]
    assert {s.paragraph_id for s in first.evidence_spans} == {"A01", "C01"}
    assert {s.paragraph_id for s in second.evidence_spans} == {"A02", "C02"}


def test_first_anniversary_followed_by_half_year(compare):
    (unit,) = compare(
        "After your first service anniversary, for the next six months, you get four days of paid annual leave.",
        "任職滿一年後，接下來半年有三天特休。",
        Topic.ANNUAL_LEAVE,
    )
    assert unit.calculation.result == "-1"
    assert [(s.start_month, s.end_month) for s in unit.segments] == [(13, 19)]


@pytest.mark.parametrize(
    "contract",
    [
        "任職第13個月至第18個月特休7日。",
        "任職第二年起特休七天。",
        "第三個服務年度，特休七天。",
        "任職未滿兩年，特休七天。",
    ],
)
def test_no_prorating_or_extrapolating_leave(compare, contract):
    (unit,) = compare(
        "Annual leave in the second service year: 8 days.", contract, Topic.ANNUAL_LEAVE
    )
    assert_no_comparison(unit)


@pytest.mark.parametrize(
    "ad,tail,contract,topic",
    [
        (
            "Rest: 2 days per week",
            ", not guaranteed",
            "每週休一天。",
            Topic.REGULAR_REST,
        ),
        ("Workers pay no housing fee", " until July", PAID, Topic.ACCOMMODATION),
        ("Housing is waived", " in part", PAID, Topic.ACCOMMODATION),
        (
            "Meal fee: TWD 40 monthly",
            " per meal",
            "每月伙食費新臺幣900元。",
            Topic.FOOD,
        ),
        ("TWD 40 per meal", " for dinner only", "每餐新臺幣50元。", Topic.FOOD),
    ],
)
def test_model_cannot_trim_a_qualifier(ad, tail, contract, topic):
    req = request_for(ad, contract, topic)
    claims = extract_local(req, ingest_pair(req))
    req.documents[0].text += tail
    (unit,) = analyze(req, ingest_pair(req), claims, mode="fixture_replay").units
    assert unit.status == Status.INSUFFICIENT_OR_UNCERTAIN
    assert unit.calculation is None


@pytest.mark.parametrize("note", ["期滿無須償還", "公司另發交通津貼", "另有通勤津貼"])
def test_unrelated_note_does_not_hide_payroll_charge(compare, note):
    (unit,) = compare(
        "Free accommodation throughout the contract.",
        f"住宿費每月新臺幣2000元，自薪資扣除，{note}。",
        Topic.ACCOMMODATION,
    )
    assert unit.reason_codes == ["FREE_VS_CHARGE"]
    assert unit.calculation is None


@pytest.mark.parametrize("note", ["期滿須償還", "公司另發住宿津貼", "部分補助"])
def test_actual_housing_adjustment_still_blocks_calculation(compare, note):
    (unit,) = compare(
        "Free accommodation throughout the contract.",
        f"住宿費每月新臺幣2000元，自薪資扣除，{note}。",
        Topic.ACCOMMODATION,
    )
    assert_no_comparison(unit)


def test_payroll_channel_is_not_a_partial_charge(compare):
    contract = "住宿費每月新臺幣2000元，自薪資扣除。"
    ad = "Dorm fee NT$1,500 per month as part of payroll, deducted from salary."
    (unit,) = compare(ad, contract, Topic.ACCOMMODATION)
    assert unit.calculation.result == "500"
    for qualifier in ("as part of rent", "for the remainder of the contract"):
        (other,) = compare(
            ad.replace("as part of payroll", qualifier), contract, Topic.ACCOMMODATION
        )
        assert_no_comparison(other)
