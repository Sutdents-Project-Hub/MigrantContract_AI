"""AI-generated regression cases for the finals workbench."""

import pytest

from app.engine import analyze
from app.ingest import ingest_pair
from app.local_extract import extract_local
from app.models import Status, Topic
from tests.test_engine import request_for, run_local
from tests.test_model_evidence import evidence, issues, make_claim


@pytest.mark.parametrize(
    "ad,contract,topic",
    [
        (
            "Monthly gross base salary is not TWD 31,250.",
            "每月稅前底薪為新臺幣31,250元。",
            Topic.INCOME,
        ),
        ("Monthly meal fee is TWD 400.", "每月伙食費並非新臺幣400元。", Topic.FOOD),
        (
            "Housing isn't NT$600 per month.",
            "每月住宿費新臺幣 600 元。",
            Topic.ACCOMMODATION,
        ),
        (
            "We do not get two scheduled days off each week.",
            "每週固定放假兩天。",
            Topic.REGULAR_REST,
        ),
    ],
)
def test_negated_amount_never_matches(ad, contract, topic):
    unit = run_local(request_for(ad, contract, topic)).units[0]
    assert unit.status == Status.INSUFFICIENT_OR_UNCERTAIN
    assert unit.calculation is None


def test_model_cannot_crop_out_negation_but_previous_sentence_is_separate():
    for lead, expected in [
        ("Monthly gross base salary is not ", True),
        ("It is not TWD 20,000. Monthly gross base salary is ", False),
    ]:
        text = lead + "TWD 34,250 per month."
        claim, doc = make_claim(text)
        claim.evidence_spans = [evidence(doc, start=len(lead))]
        assert bool(issues(claim, doc)) == expected


@pytest.mark.parametrize("mode", ["local", "fixture_replay"])
@pytest.mark.parametrize(
    "start,length,comparable", [(15, 6, True), (12, 6, False), (15, 3, False)]
)
def test_matching_tenure_and_duration_are_both_required(
    mode, start, length, comparable
):
    request = request_for(
        "At the fifteen-month service mark, you get nine days of paid annual leave for the six months that follow.",
        f"任職滿{start}個月後，接下來{length}個月有八天有薪特休。",
        Topic.ANNUAL_LEAVE,
    )
    docs = ingest_pair(request)
    extraction = extract_local(request, docs)
    if mode == "fixture_replay":
        for claim in extraction.claims:
            claim.conditions = [
                c for c in claim.conditions if c.kind == "service_threshold"
            ]
    unit = analyze(request, docs, extraction, mode=mode).units[0]
    if comparable:
        assert unit.status == Status.COMPARABLE_DIFFERENCE
        assert unit.calculation.result == "-1"
        assert [(s.start_month, s.end_month) for s in unit.segments] == [(16, 22)]
    else:
        assert unit.status == Status.NOT_DIRECTLY_COMPARABLE
        assert all(s.calculation is None for s in unit.segments)
