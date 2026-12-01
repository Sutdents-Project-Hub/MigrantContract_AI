"""Exploratory offline scoring of saved model extractions with current V2 rules."""

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.engine import RULES_VERSION, analyze
from app.ingest import ingest_pair
from app.models import Extraction

from .dataset import draft_pairs, load_json, sha256_bytes
from .runner import _request
from .scoring import score

SUMMARY_METRICS = {
    "accuracy": "accuracy",
    "answerable_coverage": "answerable coverage",
    "important_difference_false_reassurance_rate": "important false reassurance",
    "technical_refusal_units": "technical refusals",
}


def rescore_saved(
    dataset_path: Path, runs_path: Path, split: str, output_path: Path
) -> str:
    if output_path.exists() or output_path.is_symlink():
        raise FileExistsError("rescore output already exists")
    dataset_data = dataset_path.read_bytes()
    dataset = json.loads(dataset_data)
    saved = load_json(runs_path)
    if not isinstance(dataset, dict) or dataset.get("schema_version") != 2:
        raise ValueError("rescore-saved requires a v2 dataset")
    if (
        not isinstance(saved, dict)
        or saved.get("mode") != "live"
        or saved.get("split") != split
    ):
        raise ValueError("saved run must be live and match --split")
    if saved.get("dataset_sha256") != sha256_bytes(dataset_data):
        raise ValueError("saved run dataset hash does not match --dataset")

    pairs = {
        pair["pair_id"]: pair for pair in dataset["pairs"] if pair["split"] == split
    }
    records = saved.get("records")
    if not isinstance(records, list) or not records:
        raise ValueError("saved run has no records")
    ids = [record["pair_id"] for record in records]
    if len(set(ids)) != len(ids) or not set(ids) <= pairs.keys():
        raise ValueError("saved run contains duplicate or out-of-split pairs")

    predictions: list[dict[str, Any]] = []
    missing_extraction = []
    for record in records:
        pair_id = record["pair_id"]
        shared = record["shared_extraction"]
        if shared is None:
            missing_extraction.append(pair_id)
            continue
        request = _request(pairs[pair_id], "fixture_replay")
        try:
            extraction = Extraction.model_validate(shared["extraction"])
        except ValidationError:
            raise ValueError(f"invalid saved extraction for {pair_id}") from None
        response = analyze(
            request, ingest_pair(request), extraction, mode="fixture_replay"
        )
        predictions.append(
            {
                "pair_id": pair_id,
                "units": [unit.model_dump(mode="json") for unit in response.units],
            }
        )

    result = score(draft_pairs(dataset, set(ids), split=split), predictions)
    report = {
        "scoring_status": "exploratory saved-extraction rescoring against the author draft",
        "run_id": saved.get("run_id"),
        "execution": {
            "mode": "saved_extraction_rescore",
            "reference": "author_draft",
            "split": split,
            "rules_version": RULES_VERSION,
            "dataset_sha256": saved["dataset_sha256"],
            "missing_extraction": missing_extraction,
        },
        "variants": {"v2": result},
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")

    metrics = result["metrics"]
    return ", ".join(
        f"{label} {metrics[key]['numerator']}/{metrics[key]['denominator']}"
        for key, label in SUMMARY_METRICS.items()
    )
