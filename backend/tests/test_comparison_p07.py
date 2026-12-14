"""AI-written engineering fixtures for local rules and simulated model claims."""

import pytest

from app.engine import analyze
from app.ingest import ingest_pair
from app.local_extract import extract_local
from app.models import Condition, Period, Quantity, Status, Subtype, Topic
from tests.test_engine import request_for
from tests.test_model_evidence import issues, make_claim


def compare(ad, contract, topic, mode="local", *, missing=False):
    req = request_for(ad, contract, topic, missing=missing)
    docs = ingest_pair(req)
    result = analyze(req, docs, extract_local(req, docs), mode=mode)
    assert result.rules_version == "p0.8.3"
    assert len(result.units) == 1
    return result.units[0]


@pytest.mark.parametrize("mode", ["local", "fixture_replay"])
@pytest.mark.parametrize(
    "english,chinese,months",
    [
        (
            "Having completed eighteen full months of employment",
            "到職足十八個月後",
            "18",
        ),
        (
            "On completion of the twenty-first service month",
            "第二十一個到職月屆滿",
            "21",
        ),
        (
            "Upon the second anniversary of employment",
            "年資屆滿兩年後",
            "24",
        ),
    ],
)
def test_completed_tenure_does_not_change_the_annual_denominator(
    mode, english, chinese, months
):
    unit = compare(
        f"{english}, paid annual leave is nine days.",
        f"{chinese}，帶薪特休八日。",
        Topic.ANNUAL_LEAVE,
        mode,
    )
    assert unit.status == Status.COMPARABLE_DIFFERENCE
    assert unit.calculation.result == "-1"
    for side in unit.basis.values():
        assert side[0].conditions == [Condition(kind="service_threshold", value=months)]
        assert side[0].period == Period(unit="year", count="1")


@pytest.mark.parametrize("mode", ["local", "fixture_replay"])
@pytest.mark.parametrize(
    "late",
    [
        "第五個在職月屆滿後，房租為每月新臺幣1300元。",
        "自第六個任職月起，房租為每月新臺幣1300元。",
        "After the fifth employment month, rent is TWD 1300 monthly.",
        "Beginning with the sixth service month, rent is TWD 1300 monthly.",
    ],
)
def test_first_charge_begins_only_after_completed_month(mode, late):
    unit = compare(
        "Rent is waived throughout the contract.",
        "前五個在職月房租毋須分擔。" + late,
        Topic.ACCOMMODATION,
        mode,
    )
    assert unit.status == Status.COMPARABLE_DIFFERENCE
    assert [(s.start_month, s.end_month, s.status) for s in unit.segments] == [
        (1, 6, Status.CONSISTENT),
        (6, None, Status.COMPARABLE_DIFFERENCE),
    ]
    assert all(s.calculation is None for s in unit.segments)


@pytest.mark.parametrize("mode", ["local", "fixture_replay"])
def test_full_calendar_month_is_explicit_and_independent_of_attendance(mode):
    ad = "Pre-tax base monthly pay is TWD 32600 for each entire calendar month."
    contract = "每完整一個曆月扣稅前本薪為新臺幣32100元。"
    unit = compare(ad, contract, Topic.INCOME, mode)
    assert unit.status == Status.COMPARABLE_DIFFERENCE
    assert unit.calculation.result == "-500"
    for altered in (
        ad.replace("each entire calendar month", "each calendar month"),
        ad.replace("each entire calendar month", "each month"),
        ad + "\nFull attendance is required.",
        ad + "\nOnly on days actually worked.",
    ):
        unit = compare(altered, contract, Topic.INCOME, mode)
        assert unit.status == Status.NOT_DIRECTLY_COMPARABLE
        assert unit.calculation is None


@pytest.mark.parametrize("mode", ["local", "fixture_replay"])
def test_combined_fee_cannot_be_split_into_meals_or_housing(mode):
    combined = "Meals & accommodation cost TWD 2300 per month."
    unit = compare(combined, "膳宿費按月新臺幣2100元。", Topic.ACCOMMODATION, mode)
    assert unit.subtype == Subtype.COMBINED
    assert unit.calculation.result == "-200"
    for topic, separate in [(Topic.FOOD, "餐費"), (Topic.ACCOMMODATION, "房租")]:
        unit = compare(combined, f"{separate}每月新臺幣2300元。", topic, mode)
        assert unit.reason_codes == ["COMBINED_FEE"]
        assert unit.calculation is None


@pytest.mark.parametrize("mode", ["local", "fixture_replay"])
def test_direct_rent_payment_and_waiver_are_distinct(mode):
    ad = "The company pays rent directly to the landlord, TWD 1300 monthly."
    contract = "房租每月新臺幣1300元由員工直接付給房東。"
    unit = compare(ad, contract, Topic.ACCOMMODATION, mode)
    assert unit.reason_codes == ["PAYER_DIFF"]
    assert unit.calculation is None
    assert unit.basis["advertisement"][0].quantity.value == "1300"
    for waiver in (
        "Workers pay nothing for lodging.",
        "房租由公司負擔，員工毋須分擔。",
    ):
        unit = compare(waiver, contract, Topic.ACCOMMODATION, mode)
        assert unit.reason_codes == ["FREE_VS_CHARGE"]
        assert unit.calculation is None


@pytest.mark.parametrize("mode", ["local", "fixture_replay"])
def test_rotation_count_is_not_the_entitlement(mode):
    unit = compare(
        "Two days off in each fourteen-day rotation.",
        "每 14 日輪期安排一日例假。",
        Topic.REGULAR_REST,
        mode,
    )
    assert unit.calculation.result == "-1"
    assert unit.basis["contract"][0].period == Period(unit="day", count="14")
    unit = compare(
        "A day of rest in a seven-day cycle.",
        "每七日休息一天。",
        Topic.REGULAR_REST,
        mode,
    )
    assert unit.status == Status.CONSISTENT
    unit = compare(
        "A day of rest in a seven-day cycle.",
        "每週休息一天。",
        Topic.REGULAR_REST,
        mode,
    )
    assert unit.reason_codes == ["PERIOD_MISMATCH"]


@pytest.mark.parametrize(
    "text,topic",
    [
        ("到職未滿兩年享有八日帶薪特休。", Topic.ANNUAL_LEAVE),
        ("到職滿一年半享有八日帶薪特休。", Topic.ANNUAL_LEAVE),
        ("房租每月新臺幣800元，雇主支付，勞工也支付。", Topic.ACCOMMODATION),
        ("房租免付，但工人需分擔。", Topic.ACCOMMODATION),
        ("住宿每月新臺幣800元。夜班除外。", Topic.ACCOMMODATION),
        ("每 7 日輪期一日例假，每月四日休息。", Topic.REGULAR_REST),
        ("One day off every seven days or every ten days.", Topic.REGULAR_REST),
        ("Monthly base wages TWD 30250, pre-tax and after withholding.", Topic.INCOME),
        ("Gross base pay TWD 30250 per month or per week.", Topic.INCOME),
        ("Gross base pay TWD 30250 USD per month.", Topic.INCOME),
    ],
)
def test_identical_unclear_or_contradictory_sources_stay_unresolved(text, topic):
    for mode in ("local", "fixture_replay"):
        unit = compare(text, text, topic, mode)
        assert unit.status in {
            Status.INSUFFICIENT_OR_UNCERTAIN,
            Status.NOT_DIRECTLY_COMPARABLE,
        }
        assert unit.calculation is None


@pytest.mark.parametrize(
    "text",
    [
        "房租並非毋須分擔。",
        "住宿費雇主毋須負擔。",
        "免收住宿費，每月扣薪新臺幣500元。",
        "Housing: workers do not have to pay, payroll deduction TWD 700.",
    ],
)
def test_cannot_invent_a_waiver(text):
    claim, doc = make_claim(
        text,
        topic=Topic.ACCOMMODATION,
        subtype=Subtype.ACCOMMODATION,
        quantity=Quantity(kind="exact", value="0"),
        currency=None,
        period=Period(),
    )
    assert issues(claim, doc)


def test_missing_or_wrong_condition_cannot_use_incidental_numbers():
    claim, doc = make_claim(
        "After the twelfth service month, rent is TWD 34250 monthly.",
        topic=Topic.ACCOMMODATION,
        subtype=Subtype.ACCOMMODATION,
        conditions=[Condition(kind="service_month_start", value="13")],
    )
    assert not issues(claim, doc)
    claim.conditions[0].value = "12"
    assert issues(claim, doc)
    claim.conditions.clear()
    assert issues(claim, doc)
    claim, doc = make_claim("Monthly base pay TWD 34250 on days actually worked.")
    claim.conditions = [Condition(kind="attendance", value="required")]
    assert issues(claim, doc)
    claim, doc = make_claim("Base pay TWD 34250 per month.")
    claim.conditions = [Condition(kind="full_month", value="true")]
    assert issues(claim, doc)


def test_no_inferred_gross_or_amount_from_tenure():
    req = request_for(
        "Monthly base pay TWD 34100.", "每月基本薪資新臺幣33100元。", Topic.INCOME
    )
    docs = ingest_pair(req)
    extraction = extract_local(req, docs)
    for claim in extraction.claims:
        claim.tax_basis = "gross"
    result = analyze(req, docs, extraction, mode="fixture_replay")
    assert result.units[0].status == Status.INSUFFICIENT_OR_UNCERTAIN
    assert result.units[0].calculation is None
    claim, doc = make_claim(
        "After completing five months of employment, gross base salary is TWD 34250 monthly.",
        conditions=[Condition(kind="service_threshold", value="5")],
        tax_basis="gross",
    )
    assert not issues(claim, doc)
    claim.quantity.value = "5"
    assert issues(claim, doc)


def test_service_month_is_not_a_recurring_period_and_day_count_cannot_swap():
    claim, doc = make_claim(
        "After completing five months of employment, gross base salary is TWD 34250.",
        conditions=[Condition(kind="service_threshold", value="5")],
        tax_basis="gross",
    )
    assert issues(claim, doc)
    claim, doc = make_claim(
        "每 8 日輪期安排兩日例假。",
        topic=Topic.REGULAR_REST,
        subtype=Subtype.REST,
        unit="days",
        currency=None,
        quantity=Quantity(kind="exact", value="2"),
        period=Period(unit="day", count="8"),
    )
    assert not issues(claim, doc)
    claim.quantity.value = "8"
    assert issues(claim, doc)
    claim.quantity.value = "2"
    claim.period.count = "2"
    assert issues(claim, doc)


def test_missing_attachment_still_blocks_matching_fees():
    text = "住宿和伙食費每月合計新臺幣2700元。"
    assert compare(text, text, Topic.ACCOMMODATION, missing=True).reason_codes == [
        "SOURCE_INCOMPLETE"
    ]


@pytest.mark.parametrize("tail", [", or USD", ", or per week", ", or every two months"])
def test_cropping_a_conflicting_unit_cannot_restore_a_match(tail):
    clause = "Gross base pay TWD 32000 monthly"
    req = request_for(clause, clause + tail, Topic.INCOME)
    docs = ingest_pair(req)
    extraction = extract_local(req, docs)
    # The simulated model copies only the first rate and its period.
    extraction.claims[1].period = Period(unit="month", count="1")
    span = extraction.claims[1].evidence_spans[0]
    span.quote = clause
    span.end_char = len(clause)
    result = analyze(req, docs, extraction, mode="fixture_replay")
    assert "CONTEXT_UNVERIFIED" in result.units[0].reason_codes
    assert result.units[0].calculation is None


def test_period_evidence_need_not_match_local_grammar():
    claim, doc = make_claim(
        "以完整曆月計算的底薪為新臺幣34250元。",
        conditions=[Condition(kind="full_month", value="true")],
    )
    assert not issues(claim, doc)
    claim, doc = make_claim(
        "在職期間，住宿費共新臺幣34250元。",
        topic=Topic.ACCOMMODATION,
        subtype=Subtype.ACCOMMODATION,
        period=Period(unit="contract", count="1"),
    )
    assert not issues(claim, doc)
    claim, doc = make_claim(
        "One day of rest in any group of ten days.",
        topic=Topic.REGULAR_REST,
        subtype=Subtype.REST,
        unit="days",
        currency=None,
        quantity=Quantity(kind="exact", value="1"),
        period=Period(unit="day", count="10"),
    )
    assert not issues(claim, doc)
    claim.period.count = "9"
    assert issues(claim, doc)


def test_rotation_without_a_stated_entitlement_is_not_a_day_count():
    claim, doc = make_claim(
        "Rest days are scheduled in a ten-day rotation.",
        topic=Topic.REGULAR_REST,
        subtype=Subtype.REST,
        unit="days",
        currency=None,
        quantity=Quantity(kind="exact", value="10"),
        period=Period(unit="day", count="10"),
    )
    assert issues(claim, doc)


@pytest.mark.parametrize("disclaimer", ["未列項目不代表免費", "未載明不等於免收"])
def test_disclaimer_does_not_waive_a_combined_charge(disclaimer):
    text = f"膳宿費每月新臺幣2400元，{disclaimer}。"
    for mode in ("local", "fixture_replay"):
        unit = compare(
            "Room and board TWD 2200 per month.", text, Topic.ACCOMMODATION, mode
        )
        assert unit.calculation.result == "200"
    claim, doc = make_claim(
        "膳宿費說明：" + disclaimer,
        topic=Topic.ACCOMMODATION,
        subtype=Subtype.COMBINED,
        quantity=Quantity(kind="exact", value="0"),
        period=Period(),
        currency=None,
    )
    assert issues(claim, doc)


def test_disclaimed_weekly_conversion_is_not_a_rest_period():
    text = "Three days off per month, no weekly conversion is implied."
    for mode in ("local", "fixture_replay"):
        unit = compare(text, "每月有三日例假。", Topic.REGULAR_REST, mode)
        assert unit.status == Status.CONSISTENT
        assert unit.basis["advertisement"][0].period == Period(unit="month", count="1")
    claim, doc = make_claim(
        "Three days off, no weekly conversion is implied.",
        topic=Topic.REGULAR_REST,
        subtype=Subtype.REST,
        unit="days",
        currency=None,
        quantity=Quantity(kind="exact", value="3"),
        period=Period(unit="week", count="1"),
    )
    assert issues(claim, doc)


@pytest.mark.parametrize("mode", ["local", "fixture_replay"])
@pytest.mark.parametrize(
    "ad",
    [
        "Workers will not pay any dormitory fee.",
        "Employees won't pay any accommodation charges.",
        "You do not pay any housing fees.",
    ],
)
def test_explicit_worker_waiver_without_amount_or_cycle(ad, mode):
    unit = compare(
        ad, "住宿費每月新臺幣 2,000 元、由勞工自付。", Topic.ACCOMMODATION, mode
    )
    assert unit.status == Status.COMPARABLE_DIFFERENCE
    assert "FREE_VS_CHARGE" in unit.reason_codes
    assert unit.calculation is None


@pytest.mark.parametrize(
    "ad",
    [
        "Workers will not pay the full dormitory fee.",
        "Workers will not pay any dormitory fee directly.",
        "Workers will not pay any dormitory fee for the first month.",
        "The company will not pay any dormitory fee.",
        "Workers will not pay any dormitory fee; monthly payroll deductions apply.",
    ],
)
def test_limited_waiver_does_not_prove_unconditional_zero(ad):
    reply = compare(ad, "住宿費每月新臺幣 2,000 元、由勞工自付。", Topic.ACCOMMODATION)
    assert reply.status not in {Status.CONSISTENT, Status.COMPARABLE_DIFFERENCE}
    assert reply.calculation is None


def test_model_cannot_crop_waiver_to_remove_time_limit():
    waiver = "Workers will not pay any dormitory fee"
    claim, doc = make_claim(
        waiver + " until June.",
        topic=Topic.ACCOMMODATION,
        subtype=Subtype.ACCOMMODATION,
        quantity=Quantity(kind="exact", value="0"),
        currency=None,
        period=Period(),
    )
    span = claim.evidence_spans[0]
    span.quote = waiver
    span.end_char = len(waiver)
    assert issues(claim, doc) == ["CONTEXT_UNVERIFIED"]
