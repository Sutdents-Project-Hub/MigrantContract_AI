"""Blind independent annotation exchange; never infers a human answer or identity."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

from .dataset import freeze, load_json, sha256_bytes, verify_freeze
from .scoring import STATUSES, validate_gold, validate_review_record

AGREEMENT_FIELDS = (
    "status",
    "alignment_kind",
    "anchor_quote",
    "condition_key",
    "conditions",
    "quantity",
    "allowed_operations",
    "evidence_spans",
    "importance",
    "reason_codes",
)


def _write_new(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def _roster(dataset: dict[str, Any], split: str) -> dict[str, dict[str, Any]]:
    if dataset.get("schema_version") != 2:
        raise ValueError(
            "blind sheets require v2's separate task roster and reference records"
        )
    return {p["pair_id"]: p for p in dataset["pairs"] if p["split"] == split}


def _paragraphs(document: dict[str, Any]) -> list[dict[str, Any]]:
    side = "A" if document["role"] == "advertisement" else "C"
    return [
        {
            "paragraph_id": f"{side}{index:02d}",
            "text": match.group(),
            "document_start_char": match.start(),
            "document_end_char": match.end(),
            "paragraph_char_range": [0, len(match.group())],
        }
        for index, match in enumerate(
            (
                m
                for m in re.finditer(r"[^\r\n]+", document["text"])
                if m.group().strip()
            ),
            1,
        )
    ]


def prepare_blind_sheets(
    dataset_path: Path, freeze_path: Path, out_dir: Path, split: str = "candidate_test"
) -> list[Path]:
    ok, reason = verify_freeze(dataset_path, freeze_path)
    if not ok:
        raise ValueError(reason)
    dataset = load_json(dataset_path)
    pairs = []
    for pair in _roster(dataset, split).values():
        documents = [
            {**document, "paragraphs": _paragraphs(document)}
            for document in pair["documents"]
        ]
        units = []
        for task in pair["annotation_tasks"]:
            units.append(
                {
                    **task,
                    "alignment_kind": None,
                    "anchor_quote": None,
                    "anchor_claim_id": None,
                    "contract_claim_ids": [],
                    "condition_key": None,
                    "conditions": None,
                    "quantity": None,
                    "allowed_operations": None,
                    "status": None,
                    "reason_codes": [],
                    "evidence_spans": [],
                    "importance": None,
                    "rationale": None,
                    "inspected_paragraph_ids": {"A": [], "C": []},
                }
            )
        pairs.append(
            {
                "pair_id": pair["pair_id"],
                "family_id": pair["family_id"],
                "split": split,
                "documents": documents,
                "units": units,
            }
        )
    paths = [out_dir / "annotator-A.json", out_dir / "annotator-B.json"]
    if any(path.exists() for path in paths):
        raise FileExistsError(
            "blind sheet output exists; preserve original independent inputs"
        )
    # Whitelist export: no authoring_reference, hypotheses,
    # model responses, authored evidence anchors, conditions or importance hints.
    for role, path in zip(("A", "B"), paths, strict=True):
        _write_new(
            path,
            {
                "schema_version": 2,
                "sheet_role": role,
                "review_status": "blank_independent_sheet",
                "dataset_sha256": sha256_bytes(dataset_path.read_bytes()),
                "freeze_sha256": sha256_bytes(freeze_path.read_bytes()),
                "split": split,
                "annotator_id": None,
                "completed_by_human": False,
                "independence_attested": False,
                "pairs": pairs,
            },
        )
    return paths


def _read_sheet(
    path: Path,
    role: str | None,
    dataset_path: Path,
    freeze_path: Path,
    roster: dict[str, dict[str, Any]],
    split: str,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    sheet = load_json(path)
    if not isinstance(sheet, dict) or sheet.get("split") != split:
        raise ValueError(f"wrong independent sheet split; expected {split}")
    if role is None:
        role = sheet.get("sheet_role")
    if role not in ("A", "B") or sheet.get("sheet_role") != role:
        raise ValueError("wrong independent sheet role")
    if sheet.get("dataset_sha256") != sha256_bytes(
        dataset_path.read_bytes()
    ) or sheet.get("freeze_sha256") != sha256_bytes(freeze_path.read_bytes()):
        raise ValueError(f"{role}: sheet dataset/freeze hashes differ")
    if (
        not isinstance(sheet.get("annotator_id"), str)
        or not sheet["annotator_id"].strip()
        or sheet.get("completed_by_human") is not True
        or sheet.get("independence_attested") is not True
    ):
        raise ValueError(
            f"{role}: explicit human identity and independent completion attestations required"
        )
    rows: dict[str, dict[str, Any]] = {}
    pairs = sheet.get("pairs", [])
    if (
        not isinstance(pairs, list)
        or len(pairs) != len(roster)
        or not all(isinstance(pair, dict) for pair in pairs)
        or {p.get("pair_id") for p in pairs} != set(roster)
    ):
        raise ValueError(f"{role}: pair roster differs")
    for pair in pairs:
        original = roster[pair["pair_id"]]
        if pair.get("split") != split:
            raise ValueError(f"{role}: pair split differs; expected {split}")
        if pair.get("family_id") != original["family_id"]:
            raise ValueError(f"{role}: family provenance differs")
        source_documents = {d["document_id"]: d["text"] for d in original["documents"]}
        sheet_documents = pair.get("documents", [])
        if (
            not isinstance(sheet_documents, list)
            or len(sheet_documents) != 2
            or not all(isinstance(document, dict) for document in sheet_documents)
            or {d.get("document_id"): d.get("text") for d in sheet_documents}
            != source_documents
        ):
            raise ValueError(f"{role}: original source documents were altered")
        expected = {
            task["unit_id"]: task["topic"] for task in original["annotation_tasks"]
        }
        units = pair.get("units", [])
        if (
            not isinstance(units, list)
            or len(units) != len(expected)
            or not all(isinstance(unit, dict) for unit in units)
            or {u.get("unit_id") for u in units} != set(expected)
        ):
            raise ValueError(f"{role}: complete, unique task roster required")
        for unit in units:
            if unit.get("topic") != expected[unit["unit_id"]]:
                raise ValueError(f"{role}: task topic differs")
            errors = validate_review_record(unit, original)
            if errors:
                raise ValueError(f"{role}/{unit['unit_id']}: " + "; ".join(errors))
            rows[unit["unit_id"]] = unit
    return sheet, rows


def _annotation_differences(
    rows_a: dict[str, dict[str, Any]], rows_b: dict[str, dict[str, Any]]
) -> dict[str, list[str]]:
    differences = {}
    for key, row in rows_a.items():
        fields = [
            field
            for field in AGREEMENT_FIELDS
            if row.get(field) != rows_b[key].get(field)
        ]
        if fields:
            differences[key] = fields
    return differences


def merge_annotations(
    dataset_path: Path,
    freeze_path: Path,
    annotation_a: Path,
    annotation_b: Path,
    agreement_path: Path,
    *,
    adjudication_path: Path | None = None,
    gold_path: Path | None = None,
    gold_freeze_path: Path | None = None,
) -> dict[str, Any]:
    ok, reason = verify_freeze(dataset_path, freeze_path)
    if not ok:
        raise ValueError(reason)
    dataset = load_json(dataset_path)
    split = "candidate_test"
    roster = _roster(dataset, split)
    a, rows_a = _read_sheet(annotation_a, "A", dataset_path, freeze_path, roster, split)
    b, rows_b = _read_sheet(annotation_b, "B", dataset_path, freeze_path, roster, split)
    if (
        a["annotator_id"].strip() == b["annotator_id"].strip()
        or annotation_a.resolve() == annotation_b.resolve()
    ):
        raise ValueError(
            "two distinct independently identified annotators and inputs required"
        )
    n = len(rows_a)
    differences = _annotation_differences(rows_a, rows_b)
    agree = n - sum("status" in fields for fields in differences.values())
    expected_agreement = (
        sum(
            sum(row["status"] == status for row in rows_a.values())
            * sum(row["status"] == status for row in rows_b.values())
            for status in STATUSES
        )
        / n**2
    )
    po = agree / n
    disagreements = [
        {
            "unit_id": key,
            "different_fields": fields,
            "annotation_a": rows_a[key],
            "annotation_b": rows_b[key],
        }
        for key, fields in differences.items()
    ]
    report = {
        "review_status": "pre_adjudication_agreement_not_gold",
        "dataset_sha256": sha256_bytes(dataset_path.read_bytes()),
        "annotation_a_sha256": sha256_bytes(annotation_a.read_bytes()),
        "annotation_b_sha256": sha256_bytes(annotation_b.read_bytes()),
        "annotators": [a["annotator_id"], b["annotator_id"]],
        "status_agreement": {"numerator": agree, "denominator": n, "value": po},
        "cohen_kappa": (po - expected_agreement) / (1 - expected_agreement)
        if expected_agreement < 1
        else None,
        "warning": "Small synthetic sample; units within a pair are correlated. Agreement is not accuracy or proof of independence.",
        "per_status": {
            status: {
                "both": sum(
                    rows_a[key]["status"] == rows_b[key]["status"] == status
                    for key in rows_a
                ),
                "either": sum(
                    status in {rows_a[key]["status"], rows_b[key]["status"]}
                    for key in rows_a
                ),
            }
            for status in STATUSES
        },
        "per_pair": {
            pair_id: {
                "numerator": sum(
                    rows_a[t["unit_id"]]["status"] == rows_b[t["unit_id"]]["status"]
                    for t in pair["annotation_tasks"]
                ),
                "denominator": len(pair["annotation_tasks"]),
            }
            for pair_id, pair in roster.items()
        },
        "disagreements": disagreements,
        "adjudication_template": {
            "adjudicator_id": None,
            "completed_by_human": False,
            "independence_attested": False,
            "dataset_sha256": sha256_bytes(dataset_path.read_bytes()),
            "annotation_a_sha256": sha256_bytes(annotation_a.read_bytes()),
            "annotation_b_sha256": sha256_bytes(annotation_b.read_bytes()),
            "units": [
                {"unit_id": key, "resolved": False, "resolution": None}
                for key in rows_a
            ],
            "spreadsheet_context": {
                "annotators": [a["annotator_id"], b["annotator_id"]],
                "pairs": [
                    {
                        "pair_id": pair_id,
                        "documents": original["documents"],
                        "units": original["annotation_tasks"],
                    }
                    for pair_id, original in roster.items()
                ],
                "reviews": {
                    key: {
                        side: {
                            field: record.get(field)
                            for field in (
                                *AGREEMENT_FIELDS,
                                "anchor_claim_id",
                                "contract_claim_ids",
                                "inspected_paragraph_ids",
                                "rationale",
                            )
                        }
                        for side, record in (("A", rows_a[key]), ("B", rows_b[key]))
                    }
                    for key in rows_a
                },
            },
        },
    }
    outputs = [agreement_path] + (
        [gold_path, gold_freeze_path] if adjudication_path else []
    )
    if any(path is None for path in outputs) or len(
        {p.resolve() for p in outputs if p is not None}
    ) != len(outputs):
        raise ValueError(
            "distinct output paths required; adjudication requires --gold-output and --gold-freeze"
        )
    if any(path.exists() for path in outputs if path is not None):
        raise FileExistsError(
            "annotation output exists; preserve originals and use a versioned path"
        )
    if not adjudication_path:
        if gold_path or gold_freeze_path:
            raise ValueError(
                "gold outputs require an actual third-person adjudication input"
            )
        _write_new(agreement_path, report)
        return report
    adjudication = load_json(adjudication_path)
    judge = adjudication.get("adjudicator_id")
    if (
        not isinstance(judge, str)
        or not judge.strip()
        or judge.strip() in {a["annotator_id"].strip(), b["annotator_id"].strip()}
        or adjudication.get("completed_by_human") is not True
        or adjudication.get("independence_attested") is not True
    ):
        raise ValueError(
            "independently identified third human adjudicator and attestations required"
        )
    for field in ("dataset_sha256", "annotation_a_sha256", "annotation_b_sha256"):
        if adjudication.get(field) != report[field]:
            raise ValueError("adjudication input provenance mismatch: " + field)
    decisions = adjudication.get("units", [])
    if (
        not isinstance(decisions, list)
        or len(decisions) != n
        or {d.get("unit_id") for d in decisions} != set(rows_a)
    ):
        raise ValueError(
            "every task requires a unique explicit adjudication, including A/B agreements"
        )
    by_id = {decision["unit_id"]: decision for decision in decisions}
    gold_pairs = []
    for pair_id, original in roster.items():
        units = []
        for task in original["annotation_tasks"]:
            key = task["unit_id"]
            decision = by_id[key]
            resolution = decision.get("resolution")
            if (
                decision.get("resolved") is not True
                or not isinstance(resolution, dict)
                or resolution.get("unit_id") != key
                or resolution.get("topic") != task["topic"]
            ):
                raise ValueError(key + ": explicit completed resolution required")
            errors = validate_review_record(resolution, original)
            if errors:
                raise ValueError(key + ": " + "; ".join(errors))
            unit = copy.deepcopy(resolution)
            unit.update(
                {
                    "review_status": "human_adjudicated",
                    "annotation_a": {
                        **copy.deepcopy(rows_a[key]),
                        "annotator_id": a["annotator_id"],
                    },
                    "annotation_b": {
                        **copy.deepcopy(rows_b[key]),
                        "annotator_id": b["annotator_id"],
                    },
                    "adjudication": {
                        **copy.deepcopy(resolution),
                        "adjudicator_id": judge,
                        "resolved": True,
                    },
                }
            )
            units.append(unit)
        gold_pairs.append(
            {
                "pair_id": pair_id,
                "family_id": original["family_id"],
                "split": split,
                "units": units,
            }
        )
    gold = {
        "schema_version": 2,
        "review_status": "human_adjudicated",
        "gold_frozen": True,
        "split": split,
        "dataset_sha256": report["dataset_sha256"],
        "annotators": [
            {"annotator_id": a["annotator_id"]},
            {"annotator_id": b["annotator_id"]},
        ],
        "adjudicator_id": judge,
        "human_completion_attested": True,
        "independence_attested": True,
        "input_sha256": {
            "a": report["annotation_a_sha256"],
            "b": report["annotation_b_sha256"],
            "adjudication": sha256_bytes(adjudication_path.read_bytes()),
        },
        "agreement": {
            k: v
            for k, v in report.items()
            if k not in {"adjudication_template", "disagreements"}
        },
        "pairs": gold_pairs,
    }
    assert gold_path is not None and gold_freeze_path is not None
    errors = validate_gold(gold, dataset_path, gold_path)
    if errors:
        raise ValueError("gold validation failed: " + "; ".join(errors))
    _write_new(gold_path, gold)
    freeze(dataset_path, gold_freeze_path, gold_path)
    _write_new(agreement_path, report)
    return report
