"""AI 撰寫的資料與計分器測試，所有回應均為手寫模擬，無引擎推論。"""

import json
from collections import Counter

import pytest

from app.models import (
    Calculation,
    CompareResponse,
    ComparisonUnit,
    Segment,
    Status,
    Subtype,
    Topic,
)
from eval.finals_probe import (
    CASES,
    DIFF,
    LEAVE,
    MATCH,
    MEAL,
    ONE,
    PAY,
    REST,
    ROOM,
    UNCLEAR,
    UNLIKE,
    report,
    score,
)

BY_ID = {case.id: case for case in CASES}


def calc(
    result: str = "-1500", contract: str = "36750", ad: str = "38250"
) -> Calculation:
    return Calculation(
        operation="subtract",
        operands=[contract, ad],
        result=result,
        label="delta",
        currency="TWD",
        unit="money",
    )


def row(
    topic: Topic, status: Status, amount: Calculation | None = None
) -> ComparisonUnit:
    return ComparisonUnit(
        unit_id="mock",
        topic=topic,
        subtype=Subtype.UNKNOWN,
        anchor_claim_id="a",
        contract_claim_ids=["c"],
        status=status,
        reason_codes=[],
        evidence_spans=[],
        basis={},
        calculation=amount,
        explanation_en="",
        explanation_zh="",
        questions_en=[],
        questions_zh=[],
    )


def response(*rows: ComparisonUnit) -> CompareResponse:
    return CompareResponse(
        run_id="mock",
        rules_version="test",
        mode="local",
        documents=[],
        claims=[],
        units=list(rows),
        summary_counts=dict(Counter(r.status for r in rows)),
    )


def test_frozen_structure_and_local_requests() -> None:
    assert len(BY_ID) == len(CASES) == 28
    assert len({(case.ad, case.contract) for case in CASES}) == len(CASES)
    statuses: dict[Topic, set[Status]] = {topic: set() for topic in Topic}
    for case in CASES:
        request = case.request()
        assert request.mode == "local"
        assert not request.direct_baseline and not request.cloud_consent
        assert request.topics == [e.topic for e in case.expected]
        assert [d.language for d in request.documents] == ["en", "zh-TW"]
        for target in case.expected:
            statuses[target.topic].add(target.status)
            assert (target.one_side is not None) == (target.status == ONE)
            if target.status in (MATCH, DIFF):
                assert target.values is not None
                ad, contract = target.values
                assert (ad == contract) == (target.status == MATCH)
            else:
                assert target.values is None
    for covered in statuses.values():
        assert {DIFF, MATCH} <= covered
        assert covered & {UNLIKE, UNCLEAR, ONE}
    assert set.union(*statuses.values()) == set(Status)


def test_missing_responses_do_not_improve_the_score_or_print_sources() -> None:
    result = report({})
    assert result["cases_sha256"] == (
        "b0a8514fef8ce10e88d09dbfbb7553d924db35c95de6046559769a2c0dc482e5"
    )
    assert result["expected_rows"] == 32
    assert result["major_missed"] == "13/13"
    assert result["cases_passed"] == "0/28"
    assert result["major_as_match"] == "0/13"
    assert result["forbidden_calculation"] == "0/13"
    text = json.dumps(result, ensure_ascii=False)
    for case in CASES:
        assert case.id in text
        assert case.ad not in text and case.contract not in text


def test_matches_accept_zero_or_no_delta_and_one_sided_requires_right_document() -> (
    None
):
    assert score(BY_ID["R3"], response(row(REST, MATCH))) == []
    assert (
        score(BY_ID["P3"], response(row(PAY, MATCH, calc("0", "36210", "36210")))) == []
    )
    leave = row(LEAVE, ONE)
    leave.anchor_claim_id = None
    assert not score(BY_ID["L5"], response(leave))
    leave.anchor_claim_id, leave.contract_claim_ids = "a", []
    assert "wrong_side:annual_leave" in score(BY_ID["L5"], response(leave))


def test_opposite_deltas_in_reverse_row_order() -> None:
    meal = row(MEAL, DIFF, calc("+700.00", "2250", "1550"))
    room = row(ROOM, DIFF, calc("-700", "1550", "2250"))
    assert not score(BY_ID["M1"], response(room, meal))
    assert "major_missed:food" in score(BY_ID["M1"], response(room))
    assert "missing_row:food" in score(BY_ID["M1"], response(room))
    meal.calculation = room.calculation
    assert score(BY_ID["M1"], response(room, meal)) == ["wrong_delta:food"]


def test_days_and_mixed_statuses_count_once_per_expected_row() -> None:
    days = calc("-4", "10", "14")
    days.unit, days.currency = "days", None
    leave = row(LEAVE, DIFF, days)
    mixed = response(leave, row(REST, UNLIKE), row(PAY, MATCH))
    result = report({"M2": mixed})
    assert result["cases_passed"] == "1/28"
    assert result["major_missed"] == "12/13"
    assert result["major_as_match"] == "0/13"
    leave.status = MATCH
    result = report({"M2": response(leave, leave)})
    assert result["major_missed"] == "13/13"
    assert result["major_as_match"] == "1/13"


@pytest.mark.parametrize(
    "bad", [calc("1500"), calc("-1501"), calc("-1500", "1", "1501"), calc("NaN")]
)
def test_wrong_direction_amount_or_inputs(bad: Calculation) -> None:
    assert score(BY_ID["P1"], response(row(PAY, DIFF, bad))) == ["wrong_delta:income"]
    assert score(BY_ID["P1"], response(row(PAY, DIFF))) == ["missing_delta:income"]


def test_correct_first_row_cannot_hide_false_reassurance_or_extra_topic() -> None:
    result = response(row(PAY, DIFF, calc()), row(PAY, MATCH), row(ROOM, MATCH))
    errors = score(BY_ID["P1"], result)
    assert "major_as_match:income" in errors
    assert "major_missed:income" not in errors
    assert "duplicate_row:income" in errors
    assert "unexpected_row:accommodation" in errors
    assert "major_missed:income" in score(BY_ID["P1"], response(row(PAY, UNCLEAR)))


def test_hidden_calculation_and_false_alarm_in_segment() -> None:
    trap = row(PAY, UNLIKE)
    assert not score(BY_ID["P4"], response(trap))
    trap.segments = [
        Segment(
            start_month=1,
            end_month=None,
            status=DIFF,
            reason_codes=[],
            evidence_spans=[],
            calculation=calc(),
        )
    ]
    result = response(trap, row(PAY, MATCH, calc()))
    result.subtotal = calc()
    result.summary_counts = {MATCH: 1}
    errors = score(BY_ID["P4"], result)
    assert "unexpected_subtotal" in errors
    assert "wrong_summary" in errors
    assert "false_alarm:income" in errors
    assert "unsafe_match:income" in errors
    assert errors.count("forbidden_calculation:income") == 1
