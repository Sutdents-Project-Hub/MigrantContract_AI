from app.engine import analyze
from app.example import example_request, example_scenarios
from app.ingest import ingest_pair
from app.local_extract import extract_local
from app.models import CompareRequest, Segment, Status, Subtype, Topic
from app.render import follow_up


def compare(request: CompareRequest):
    documents = ingest_pair(request)
    return analyze(request, documents, extract_local(request, documents)).units


def test_salary_question_changes_when_full_month_is_not_explicit():
    request = example_request()
    request.topics = [Topic.INCOME]
    first = compare(request)[0]
    assert first.calculation and first.calculation.result == "-1000"
    assert "稅前基本工資" in first.questions_zh[0]
    assert "figures differ" in first.questions_en[0]
    request.documents[0].text = request.documents[0].text.replace(
        "per full month", "per month"
    )
    changed = compare(request)[0]
    assert changed.calculation is None
    assert "工作滿整月" in changed.questions_zh[0]
    assert "full month" in changed.questions_en[0]
    assert "34,000" not in str(changed.questions_en)


def test_question_identifies_only_the_affected_months():
    salary, housing = compare(example_scenarios()[1]["request"])
    assert salary.questions_zh == salary.questions_en == []
    assert housing.questions_zh[0].startswith("從第 4 個月起")
    assert housing.questions_en[0].startswith("From month 4, is there a fee")
    phase = Segment(
        start_month=3,
        end_month=6,
        status=Status.COMPARABLE_DIFFERENCE,
        evidence_spans=[],
        reason_codes=["PAYER_DIFF"],
    )
    en, zh = follow_up(Subtype.FOOD, phase.reason_codes, [phase])[0]
    assert "months 3–5" in en and "第 3 至 5 個月" in zh
    phase.end_month = 4
    assert "In month 3," in follow_up(Subtype.FOOD, phase.reason_codes, [phase])[0][0]


def test_missing_tax_basis_becomes_a_question_instead_of_a_delta():
    request = example_request()
    request.topics = [Topic.INCOME]
    request.documents[0].text = "Monthly base salary is TWD 37,000."
    request.documents[1].text = "每月基本薪資新臺幣 36,000 元。"
    unit = compare(request)[0]
    assert unit.calculation is None
    assert "before or after tax" in unit.questions_en[0]
    assert "稅前還是稅後" in unit.questions_zh[0]


def test_ask_for_the_missing_basis_and_never_copy_an_untrusted_quote():
    housing, meal, leave = compare(example_scenarios()[2]["request"])
    assert "薪資扣除" in housing.questions_zh[0]
    assert "currency" in meal.questions_en[0] and "幣別" in meal.questions_zh[0]
    for unit in (housing, meal, leave):
        assert len(unit.questions_zh) == len(unit.questions_en) > 0
        assert "Ignore" not in str(unit.questions_en)
