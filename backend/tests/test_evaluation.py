from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path

import pytest

from eval.dataset import freeze, validate_payload, verify_freeze, verify_reproducible
from eval.runner import _provider, run_dataset
from eval.scoring import score
from eval.synthetic import generated_payload


def test_synthetic_data_has_twelve_distinct_nonleaking_families() -> None:
    payload = generated_payload()
    assert len(payload["pairs"]) == 12
    assert len({p["family_id"] for p in payload["pairs"]}) == 12
    assert sum(p["split"] == "dev" for p in payload["pairs"]) == 4
    assert sum(p["split"] == "candidate_test" for p in payload["pairs"]) == 8
    assert validate_payload(payload) == []
    assert verify_reproducible(payload)
    assert all(
        p["draft_annotation"]["review_status"] == "synthetic_draft_not_gold"
        for p in payload["pairs"]
    )


def test_freeze_detects_dataset_mutation(tmp_path) -> None:
    dataset = tmp_path / "draft.json"
    frozen = tmp_path / "freeze.json"
    dataset.write_text(
        json.dumps(generated_payload(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest = freeze(dataset, frozen)
    assert {"backend/app/leave_table.py", "backend/app/situations.py"} <= set(
        manifest["source_file_sha256"]
    )
    assert verify_freeze(dataset, frozen) == (
        True,
        "freeze hashes and split manifest match",
    )
    dataset.write_text(dataset.read_text(encoding="utf-8") + " ", encoding="utf-8")
    assert verify_freeze(dataset, frozen)[0] is False


def test_scorer_is_status_blind_one_to_one_and_counts_missing_extra() -> None:
    gold = [
        {
            "pair_id": "P1",
            "units": [
                {
                    "unit_id": "G1",
                    "topic": "income",
                    "anchor_claim_id": "A1",
                    "anchor_quote": "promised salary",
                    "condition_key": "full-month",
                    "status": "COMPARABLE_DIFFERENCE",
                },
                {
                    "unit_id": "G2",
                    "topic": "food",
                    "anchor_quote": "Meals are included",
                    "status": "ONE_SIDED",
                },
            ],
        }
    ]
    predictions = [
        {
            "pair_id": "P1",
            "units": [
                # Deliberately mismatching condition/status: still aligned by anchor ID;
                # labels do not influence assignment.
                {
                    "unit_id": "R1",
                    "topic": "income",
                    "anchor_claim_id": "A1",
                    "anchor_quote": "promised salary",
                    "condition_key": "wrong-condition",
                    "status": "CONSISTENT",
                },
                {
                    "unit_id": "R2",
                    "topic": "income",
                    "anchor_claim_id": "A1",
                    "anchor_quote": "promised salary",
                    "status": "COMPARABLE_DIFFERENCE",
                },
            ],
        }
    ]
    result = score(gold, predictions)
    assert result["denominators"] == {
        "gold_units": 2,
        "matched_units": 1,
        "missing_units": 1,
        "extra_units": 1,
        "predicted_evidence_spans": 0,
    }
    assert result["metrics"]["accuracy"] == {
        "numerator": 0,
        "denominator": 2,
        "value": 0.0,
    }
    assert result["metrics"]["comparable_difference_precision"] == {
        "numerator": 0,
        "denominator": 1,
        "value": 0.0,
    }
    assert result["confusion_matrix"]["ONE_SIDED"]["MISSING"] == 1
    assert result["confusion_matrix"]["EXTRA"]["COMPARABLE_DIFFERENCE"] == 1
    assert [e["kind"] for e in result["error_audit"]] == [
        "miss",
        "extra",
        "status_mismatch",
    ]


def test_evidence_alignment_ignores_claim_ids_and_handles_many_extras() -> None:
    ad_text = "Factory guarantees a gross base salary of TWD 36,000 per full month."
    contract_text = "每月基本工資為新臺幣 33,000 元。工作滿一年另有七日特休。"
    pair = {
        "pair_id": "P2",
        "documents": [
            {
                "document_id": "P2-A",
                "id": "A",
                "role": "advertisement",
                "text": ad_text,
            },
            {
                "document_id": "P2-C",
                "id": "C",
                "role": "contract",
                "text": contract_text,
            },
        ],
    }

    def span(document_id: str, paragraph_id: str, text: str, quote: str) -> dict:
        start = text.index(quote)
        return {
            "document_id": document_id,
            "paragraph_id": paragraph_id,
            "start_char": start,
            "end_char": start + len(quote),
            "quote": quote,
        }

    gold_pairs = [
        {
            **pair,
            "units": [
                {
                    "unit_id": "gold-salary",
                    "topic": "income",
                    "anchor_claim_id": "gold-A-claim",
                    "contract_claim_ids": ["gold-C-claim"],
                    "condition_key": "full-month",
                    "status": "COMPARABLE_DIFFERENCE",
                    "evidence_spans": [
                        span("A", "A01", ad_text, "gross base salary of TWD 36,000"),
                        span(
                            "C", "C01", contract_text, "每月基本工資為新臺幣 33,000 元"
                        ),
                    ],
                },
                {
                    "unit_id": "gold-leave",
                    "topic": "annual_leave",
                    "anchor_claim_id": None,
                    "contract_claim_ids": ["gold-leave-claim"],
                    "condition_key": "after-one-year",
                    "status": "ONE_SIDED",
                    "evidence_spans": [
                        span("C", "C01", contract_text, "工作滿一年另有七日特休")
                    ],
                },
                {
                    "unit_id": "gold-absent",
                    "topic": "food",
                    "anchor_claim_id": None,
                    "contract_claim_ids": [],
                    "condition_key": "full-contract",
                    "reason_codes": ["BOTH_NOT_STATED"],
                    "status": "INSUFFICIENT_OR_UNCERTAIN",
                    "evidence_spans": [],
                },
            ],
        }
    ]
    predicted_units = [
        {
            # Different claim IDs and shorter but overlapping literal citations.
            "unit_id": "wrong-condition",
            "topic": "income",
            "anchor_claim_id": "model-A-99",
            "contract_claim_ids": ["model-C-99"],
            "condition_key": "probation",
            "status": "COMPARABLE_DIFFERENCE",
            "evidence_spans": [
                span("A", "A01", ad_text, "gross base salary"),
                span("C", "C01", contract_text, "每月基本工資"),
            ],
        },
        {
            # The correct source anchor/condition wins despite a wrong status.
            "unit_id": "right-anchor",
            "topic": "income",
            "anchor_claim_id": "different-model-claim",
            "contract_claim_ids": ["different-contract-id"],
            "condition_key": "full-month",
            "status": "CONSISTENT",
            "evidence_spans": [
                span("A", "A01", ad_text, "base salary of TWD 36,000"),
                span("C", "C01", contract_text, "新臺幣 33,000 元"),
            ],
        },
        {
            # Contract-only alignment is also independent of generated claim IDs.
            "unit_id": "model-leave",
            "topic": "annual_leave",
            "anchor_claim_id": None,
            "contract_claim_ids": ["other-leave-id"],
            "condition_key": "after-one-year",
            "status": "ONE_SIDED",
            "evidence_spans": [span("C", "C01", contract_text, "滿一年另有七日特休")],
        },
        {
            "unit_id": "model-absent",
            "topic": "food",
            "anchor_claim_id": None,
            "contract_claim_ids": [],
            "condition_key": "full-contract",
            "reason_codes": ["BOTH_NOT_STATED"],
            "status": "INSUFFICIENT_OR_UNCERTAIN",
            "evidence_spans": [],
        },
    ]
    for index in range(19):
        predicted_units.append(
            {
                "unit_id": f"extra-{index}",
                "topic": "bonus",
                "anchor_claim_id": None,
                "contract_claim_ids": [f"extra-claim-{index}"],
                "status": "CONSISTENT",
                "evidence_spans": [
                    {
                        "document_id": "malformed",
                        "paragraph_id": "A01",
                        "start_char": -1,
                        "end_char": 0,
                        "quote": "bogus",
                    }
                ]
                if index == 0
                else [],
            }
        )

    result = score(gold_pairs, [{"pair_id": "P2", **pair, "units": predicted_units}])
    assert result["denominators"]["matched_units"] == 3
    assert result["denominators"]["missing_units"] == 0
    assert result["denominators"]["extra_units"] == 20
    matches = {row["gold_unit_id"]: row for row in result["matches"]}
    assert matches["gold-salary"]["pred_unit_id"] == "right-anchor"
    assert matches["gold-salary"]["predicted_status"] == "CONSISTENT"
    assert matches["gold-leave"]["pred_unit_id"] == "model-leave"
    assert matches["gold-absent"]["pred_unit_id"] == "model-absent"
    assert result["metrics"]["citation_location_presence"] == {
        "numerator": 5,
        "denominator": 6,
        "value": 5 / 6,
    }
    assert result["metrics"]["macro_f1"]["value"] == 2 / 3


def test_supported_class_without_predictions_has_zero_f1() -> None:
    result = score(
        [
            {
                "pair_id": "P3",
                "units": [
                    {
                        "unit_id": "G1",
                        "topic": "income",
                        "anchor_claim_id": "A1",
                        "status": "CONSISTENT",
                    }
                ],
            }
        ],
        [],
    )
    assert result["per_class"]["CONSISTENT"]["support"] == 1
    assert result["per_class"]["CONSISTENT"]["f1"] == 0.0
    assert result["metrics"]["macro_f1"]["value"] == 0.0


def test_fixture_replay_reads_only_compatible_saved_dev_run(tmp_path) -> None:
    dataset_path = tmp_path / "draft.json"
    freeze_path = tmp_path / "freeze.json"
    replay_path = tmp_path / "saved-run.json"
    output_path = tmp_path / "replay.json"
    dataset = generated_payload()
    dataset_path.write_text(
        json.dumps(dataset, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    freeze(dataset_path, freeze_path)
    saved_run = {
        "run_id": "saved-dev-1",
        "mode": "live",
        "split": "dev",
        "dataset_sha256": hashlib.sha256(dataset_path.read_bytes()).hexdigest(),
        "freeze_sha256": hashlib.sha256(freeze_path.read_bytes()).hexdigest(),
        "records": [
            {
                "pair_id": "P01",
                "shared_extraction": None,
                "runs": {
                    "v0": {
                        "status": "completed",
                        "output": {
                            "units": [
                                {
                                    "unit_id": "U1",
                                    "topic": "income",
                                    "anchor_claim_id": "A1",
                                    "status": "CONSISTENT",
                                    "evidence_spans": [],
                                }
                            ]
                        },
                    }
                },
            }
        ],
    }
    replay_path.write_text(json.dumps(saved_run), encoding="utf-8")
    output = asyncio.run(
        run_dataset(
            dataset_path,
            freeze_path,
            "dev",
            ["v0"],
            "fixture_replay",
            None,
            output_path,
            pair_ids=["P01"],
            replay_path=replay_path,
        )
    )
    assert output["provider_module"] == "saved_run_replay"
    assert (
        output["replay_source_sha256"]
        == hashlib.sha256(replay_path.read_bytes()).hexdigest()
    )
    assert output["records"][0]["runs"]["v0"]["replayed_from_run_id"] == "saved-dev-1"
    assert output["records"][0]["runs"]["v0"]["output"]["units"][0]["unit_id"] == "U1"


def test_provider_modes_cannot_load_dynamic_or_model_providers() -> None:
    with pytest.raises(PermissionError):
        _provider("openai", "local", "dev", False)
    with pytest.raises(PermissionError):
        _provider("anything:factory", "live", "dev", True)
    with pytest.raises(PermissionError):
        _provider("codex_cli", "live", "candidate_test", True)


def test_author_draft_reference_is_candidate_only_and_explicit(tmp_path):
    import asyncio

    from eval.runner import run_dataset

    data = Path("eval/data/raw/synthetic-draft-v2.json")
    frozen = Path("eval/data/raw/synthetic-draft-v2.20261130-final.freeze.json")
    if not data.exists() or not frozen.exists():
        pytest.skip("local synthetic dataset not present")
    out = tmp_path / "run.json"
    with pytest.raises(ValueError, match="only to candidate_test"):
        asyncio.run(
            run_dataset(
                data,
                frozen,
                "dev",
                ["v2"],
                "local",
                None,
                out,
                reference="author_draft",
            )
        )
    with pytest.raises(PermissionError):
        asyncio.run(
            run_dataset(
                data,
                frozen,
                "candidate_test",
                ["v0", "v1", "v2"],
                "local",
                None,
                out,
                reference="author_draft",
            )
        )
    assert not out.exists()


def test_draft_pairs_can_select_candidate_split():
    from eval.dataset import draft_pairs, load_json

    data = Path("eval/data/raw/synthetic-draft-v2.json")
    if not data.exists():
        pytest.skip("local synthetic dataset not present")
    payload = load_json(data)
    ids = {p["pair_id"] for p in payload["pairs"] if p["split"] == "candidate_test"}
    assert draft_pairs(payload, ids) == []
    pairs = draft_pairs(payload, ids, split="candidate_test")
    assert {p["pair_id"] for p in pairs} == ids
    assert sum(len(p["units"]) for p in pairs) == 33
