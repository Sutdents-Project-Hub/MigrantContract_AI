"""Dataset validation, leakage checks and immutable freeze manifests."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .synthetic import generated_payload


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_hash(value: Any) -> str:
    return sha256_bytes(
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
    )


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_payload(
    payload: dict[str, Any], *, expected_count: int | None = None
) -> list[str]:
    errors: list[str] = []
    pairs = payload.get("pairs")
    if not isinstance(pairs, list):
        return ["pairs must be a list"]
    generator = str(payload.get("generator"))
    compact_roster = generator in {"synthetic-pairs-v3", "synthetic-pairs-v4"}
    expected_splits = {"dev": 2 if compact_roster else 4, "candidate_test": 8}
    if expected_count is None:
        expected_count = sum(expected_splits.values())
    if len(pairs) != expected_count:
        errors.append(f"expected {expected_count} pairs, found {len(pairs)}")
    ids = [p.get("pair_id") for p in pairs]
    families = [p.get("family_id") for p in pairs]
    if len(set(ids)) != len(ids):
        errors.append("duplicate pair_id")
    if len(set(families)) != len(families):
        errors.append("duplicate family_id")
    for split, count in expected_splits.items():
        if sum(p.get("split") == split for p in pairs) != count:
            errors.append(f"split {split} must contain {count} pairs")
    if any(p.get("split") not in expected_splits for p in pairs):
        errors.append("unknown split")
    by_family: dict[str, set[str]] = {}
    by_source: dict[str, set[str]] = {}
    for pair in pairs:
        fam, split = pair.get("family_id"), pair.get("split")
        by_family.setdefault(str(fam), set()).add(str(split))
        by_source.setdefault(str(pair.get("source_family_id", fam)), set()).add(
            str(split)
        )
        if pair.get("source_type") != "synthetic_draft":
            errors.append(f"{pair.get('pair_id')}: source_type is not synthetic_draft")
        if (
            pair.get("draft_annotation", {})
            if payload.get("schema_version") == 1
            else payload.get("authoring_reference", {})
        ).get("review_status") != "synthetic_draft_not_gold":
            errors.append(
                f"{pair.get('pair_id')}: draft label incorrectly marked as gold"
            )
        docs = pair.get("documents", [])
        if len(docs) != 2:
            errors.append(f"{pair.get('pair_id')}: expected two documents")
        for doc in docs:
            actual = sha256_bytes(doc.get("text", "").encode("utf-8"))
            if pair.get("document_sha256", {}).get(doc.get("document_id")) != actual:
                errors.append(
                    f"{pair.get('pair_id')}: document hash mismatch ({doc.get('document_id')})"
                )
    if payload.get("schema_version") == 2:
        from .scoring import STATUSES, _citation_valid, _unit_kind

        version = generator.removeprefix("synthetic-pairs-") if compact_roster else "v2"
        min_units, max_units = (36, 44) if compact_roster else (48, 60)
        min_tasks = 3 if compact_roster else 4
        references = payload.get("authoring_reference", {}).get("units", [])
        if (
            not isinstance(references, list)
            or not min_units <= len(references) <= max_units
        ):
            errors.append(
                f"{version} requires {min_units}-{max_units} authored reference units"
            )
            references = []
        task_ids = [
            task.get("unit_id")
            for pair in pairs
            for task in pair.get("annotation_tasks", [])
        ]
        ref_ids = [unit.get("unit_id") for unit in references]
        if (
            len(set(task_ids)) != len(task_ids)
            or len(set(ref_ids)) != len(ref_ids)
            or set(task_ids) != set(ref_ids)
        ):
            errors.append(
                f"{version} reference/task roster must be unique and complete"
            )
        pair_map = {pair["pair_id"]: pair for pair in pairs}
        for pair in pairs:
            if not 3 <= len(pair.get("selected_topics", [])) <= 5:
                errors.append(f"{version} pair requires 3-5 selected topics")
            if not min_tasks <= len(pair.get("annotation_tasks", [])) <= 5:
                errors.append(
                    f"{version} pair requires {min_tasks}-5 authored task slots"
                )
            if {d.get("role") for d in pair.get("documents", [])} != {
                "advertisement",
                "contract",
            }:
                errors.append(
                    f"{version} requires explicit advertisement and contract sides"
                )
        for unit in references:
            pair = pair_map.get(unit.get("pair_id"))
            if (
                pair is None
                or unit.get("draft_status_hypothesis") not in STATUSES
                or unit.get("importance") not in {"ordinary", "important"}
                or not unit.get("condition_key")
            ):
                errors.append(
                    f"invalid {version} reference identity/status/importance/conditions"
                )
                continue
            if _unit_kind(unit, pair) != unit.get("alignment_kind") or any(
                not _citation_valid(pair, span)
                for span in unit.get("evidence_spans", [])
            ):
                errors.append(f"{version} reference anchor/side/evidence invalid")
    if any(len(splits) > 1 for splits in by_family.values()):
        errors.append("source family leakage across splits")
    if any(len(splits) > 1 for splits in by_source.values()):
        errors.append("source-family leakage across splits")
    if payload.get("content_sha256"):
        core = {k: v for k, v in payload.items() if k != "content_sha256"}
        if payload["content_sha256"] != canonical_hash(core):
            errors.append("dataset content_sha256 mismatch")
    return errors


def verify_reproducible(payload: dict[str, Any]) -> bool:
    version = {
        "synthetic-pairs-v1": "v1",
        "synthetic-pairs-v2": "v2",
        "synthetic-pairs-v3": "v3",
        "synthetic-pairs-v4": "v4",
    }.get(str(payload.get("generator")))
    if version is None:
        return False
    try:
        return payload == generated_payload(
            seed=int(payload.get("seed", -1)), version=version
        )
    except (ValueError, TypeError):
        return False


def draft_pairs(
    payload: dict[str, Any], pair_ids: set[str], split: str = "dev"
) -> list[dict[str, Any]]:
    """Derive exploratory references without mutating historical v1 bytes.

    The two legacy explicit 'not stated' sentences are absence notices, not
    recruitment promises. Their only anchor is the actual contract citation.
    """
    pairs = []
    for pair in payload["pairs"]:
        if pair["split"] != split or pair["pair_id"] not in pair_ids:
            continue
        if payload.get("schema_version") == 2:
            units = [
                dict(unit, status=unit["draft_status_hypothesis"])
                for unit in payload["authoring_reference"]["units"]
                if unit["pair_id"] == pair["pair_id"]
            ]
        else:
            draft = pair["draft_annotation"]
            contract_only = pair["pair_id"] in {"P03", "P09"}
            spans = []
            for doc in pair["documents"]:
                if contract_only and doc["role"] == "advertisement":
                    continue
                side = "A" if doc["role"] == "advertisement" else "C"
                for index, line in enumerate(
                    (
                        m.group()
                        for m in re.finditer(r"[^\r\n]+", doc["text"])
                        if m.group().strip()
                    ),
                    1,
                ):
                    spans.append(
                        {
                            "document_id": side,
                            "paragraph_id": f"{side}{index:02d}",
                            "start_char": 0,
                            "end_char": len(line),
                            "quote": line,
                        }
                    )
            units = [
                {
                    "unit_id": pair["pair_id"] + "-DRAFT",
                    "topic": draft["topic"],
                    "subtype": draft["subtype"],
                    "alignment_kind": "contract_only"
                    if contract_only
                    else "advertisement_anchor",
                    "anchor_quote": None
                    if contract_only
                    else draft["evidence_quotes"][0],
                    "evidence_spans": spans,
                    "status": draft["draft_status_hypothesis"],
                    "importance": "unreviewed",
                }
            ]
        pairs.append(
            {"pair_id": pair["pair_id"], "documents": pair["documents"], "units": units}
        )
    return pairs


def freeze(
    dataset_path: Path, output_path: Path, annotation_path: Path | None = None
) -> dict[str, Any]:
    if output_path.exists():
        raise FileExistsError(
            f"freeze already exists: {output_path}; create a new versioned path to refreeze"
        )
    payload = load_json(dataset_path)
    errors = validate_payload(payload)
    if errors:
        raise ValueError("dataset validation failed: " + "; ".join(errors))
    annotation_hash = None
    if annotation_path:
        from .scoring import validate_gold

        if not annotation_path.is_file():
            raise ValueError("annotation file does not exist")
        gate_errors = validate_gold(
            load_json(annotation_path), dataset_path, annotation_path
        )
        if gate_errors:
            raise PermissionError(
                "cannot freeze unvalidated human gold: " + "; ".join(gate_errors)
            )
        annotation_hash = sha256_bytes(annotation_path.read_bytes())
    repo_root = Path(__file__).resolve().parents[2]
    source_paths = [
        "backend/app/models.py",
        "backend/app/ingest.py",
        "backend/app/local_extract.py",
        "backend/app/leave_table.py",
        "backend/app/situations.py",
        "backend/app/validation.py",
        "backend/app/text_rules.py",
        "backend/app/render.py",
        "backend/app/providers/base.py",
        "backend/app/providers/prompts.py",
        "backend/app/providers/openai.py",
        "backend/app/providers/codex_cli.py",
        "backend/eval/cli.py",
        "backend/eval/runner.py",
        "backend/eval/scoring.py",
        "backend/eval/synthetic.py",
        "backend/eval/synthetic_v2.py",
        "backend/eval/dataset.py",
        "backend/eval/annotate_helper.py",
        "backend/pyproject.toml",
        "backend/uv.lock",
        "docs/comparison-engine.md",
    ]
    if payload.get("generator") == "synthetic-pairs-v3":
        source_paths.append("backend/eval/synthetic_v3.py")
    if payload.get("generator") == "synthetic-pairs-v4":
        source_paths.append("backend/eval/synthetic_v4.py")
    if (repo_root / "backend/app/engine.py").is_file():
        source_paths.append("backend/app/engine.py")
    source_hashes = {
        name: sha256_bytes((repo_root / name).read_bytes())
        for name in source_paths
        if (repo_root / name).is_file()
    }
    manifest = {
        "freeze_id": "draft-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_path": str(dataset_path),
        "dataset_sha256": sha256_bytes(dataset_path.read_bytes()),
        "dataset_content_sha256": payload.get("content_sha256"),
        "annotation_path": str(annotation_path) if annotation_path else None,
        "annotation_sha256": annotation_hash,
        "source_file_sha256": source_hashes,
        "prompt_sha256": source_hashes.get("backend/app/providers/prompts.py"),
        "rules_sha256": source_hashes.get("backend/app/engine.py")
        or source_hashes.get("docs/comparison-engine.md"),
        "generator": payload.get("generator"),
        "split_manifest": {p["pair_id"]: p["split"] for p in payload["pairs"]},
        "family_manifest": {p["pair_id"]: p["family_id"] for p in payload["pairs"]},
        "review_status": "human_adjudicated"
        if annotation_hash
        else "synthetic_draft_not_gold",
        "scoring_authorized": bool(annotation_hash),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def verify_freeze(dataset_path: Path, freeze_path: Path) -> tuple[bool, str]:
    manifest = load_json(freeze_path)
    if manifest.get("dataset_sha256") != sha256_bytes(dataset_path.read_bytes()):
        return False, "dataset file hash differs from frozen manifest"
    payload = load_json(dataset_path)
    if manifest.get("dataset_content_sha256") != payload.get("content_sha256"):
        return False, "dataset content hash differs from frozen manifest"
    if manifest.get("split_manifest") != {
        p["pair_id"]: p["split"] for p in payload["pairs"]
    }:
        return False, "split manifest differs"
    if manifest.get("family_manifest") != {
        p["pair_id"]: p["family_id"] for p in payload["pairs"]
    }:
        return False, "family manifest differs"
    if manifest.get("annotation_sha256"):
        annotation_path = Path(manifest.get("annotation_path") or "")
        if (
            not annotation_path.is_file()
            or sha256_bytes(annotation_path.read_bytes())
            != manifest["annotation_sha256"]
        ):
            return False, "frozen annotation file changed or missing"
    repo_root = Path(__file__).resolve().parents[2]
    for name, expected in manifest.get("source_file_sha256", {}).items():
        path = repo_root / name
        if not path.is_file() or sha256_bytes(path.read_bytes()) != expected:
            return False, f"frozen source changed or missing: {name}"
    return True, "freeze hashes and split manifest match"
