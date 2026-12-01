"""Offline CLI tests using a small fictional dataset and fake live record."""

import json

import pytest

from app.engine import RULES_VERSION
from app.ingest import ingest_pair
from app.local_extract import extract_local
from app.models import Status, Subtype, Topic
from eval.cli import main
from eval.dataset import sha256_bytes
from eval.runner import _request


@pytest.mark.parametrize("split", ["dev", "candidate_test"])
def test_rescore_saved_recalculates_v2_without_provider_or_freeze(
    split, tmp_path, monkeypatch, capsys
):
    def unexpected_provider(*args, **kwargs):
        pytest.fail("rescoring must not initialize a provider")

    monkeypatch.setattr("eval.runner._provider", unexpected_provider)
    pair = {
        "pair_id": "fictional",
        "split": split,
        "selected_topics": ["income"],
        "documents": [
            {
                "role": role,
                "text": f"Gross monthly base pay is TWD {amount}.",
                "language": "en",
            }
            for role, amount in (("advertisement", "30500"), ("contract", "30000"))
        ],
    }
    request = _request(pair, "fixture_replay")
    saved_extraction = extract_local(request, ingest_pair(request))
    dataset = tmp_path / "dataset.json"
    dataset.write_text(
        json.dumps(
            {
                "schema_version": 2,
                "pairs": [pair],
                "authoring_reference": {
                    "units": [
                        {
                            "pair_id": "fictional",
                            "unit_id": "draft1",
                            "topic": Topic.INCOME,
                            "subtype": Subtype.BASE_SALARY,
                            "draft_status_hypothesis": Status.COMPARABLE_DIFFERENCE,
                            "importance": "important",
                            "evidence_spans": [
                                claim.evidence_spans[0].model_dump()
                                for claim in saved_extraction.claims
                            ],
                        }
                    ]
                },
            }
        ),
        encoding="utf-8",
    )
    runs = tmp_path / "runs.json"
    runs.write_text(
        json.dumps(
            {
                "run_id": "fake-live",
                "mode": "live",
                "split": split,
                "dataset_sha256": sha256_bytes(dataset.read_bytes()),
                "records": [
                    {
                        "pair_id": "fictional",
                        "runs": {"v2": {"output": {"units": []}}},
                        "shared_extraction": {
                            "extraction": saved_extraction.model_dump(mode="json")
                        },
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "scores.json"
    args = [
        "rescore-saved",
        "--dataset",
        str(dataset),
        "--runs",
        str(runs),
        "--split",
        split,
        "--output",
        str(output),
    ]
    assert main(args) == 0
    assert capsys.readouterr().out == (
        "accuracy 1/1, answerable coverage 1/1, "
        "important false reassurance 0/1, technical refusals 0/1\n"
    )
    before = output.read_bytes()
    report = json.loads(before)
    assert report["scoring_status"].startswith("exploratory saved-extraction rescoring")
    assert report["execution"]["rules_version"] == RULES_VERSION
    assert report["variants"]["v2"]["matches"][0]["correct"]
    assert main(args) == 2
    assert "already exists" in capsys.readouterr().err
    assert output.read_bytes() == before

    other_output = tmp_path / "wrong-split.json"
    args[-1] = str(other_output)
    args[-3] = "dev" if split == "candidate_test" else "candidate_test"
    assert main(args) == 2
    assert "match --split" in capsys.readouterr().err
    assert not other_output.exists()
