"""Dataset validation, leakage checks and immutable freeze manifests."""

from __future__ import annotations

import hashlib
import json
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


def validate_payload(payload: dict[str, Any], *, expected_count: int = 12) -> list[str]:
    errors: list[str] = []
    pairs = payload.get("pairs")
    if not isinstance(pairs, list):
        return ["pairs must be a list"]
    if len(pairs) != expected_count:
        errors.append(f"expected {expected_count} pairs, found {len(pairs)}")
    ids = [p.get("pair_id") for p in pairs]
    families = [p.get("family_id") for p in pairs]
    if len(set(ids)) != len(ids):
        errors.append("duplicate pair_id")
    if len(set(families)) != len(families):
        errors.append("duplicate family_id")
    expected_splits = {"dev": 4, "candidate_test": 8}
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
            pair.get("draft_annotation", {}).get("review_status")
            != "synthetic_draft_not_gold"
        ):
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
    return payload == generated_payload(seed=int(payload.get("seed", -1)))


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
    if annotation_path and annotation_path.exists():
        annotation_hash = sha256_bytes(annotation_path.read_bytes())
    repo_root = Path(__file__).resolve().parents[2]
    source_paths = [
        "backend/app/models.py",
        "backend/app/ingest.py",
        "backend/app/local_extract.py",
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
        "backend/pyproject.toml",
        "backend/uv.lock",
        "docs/comparison-engine.md",
    ]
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
        "review_status": "synthetic_draft_not_gold",
        "scoring_authorized": False,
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
    repo_root = Path(__file__).resolve().parents[2]
    for name, expected in manifest.get("source_file_sha256", {}).items():
        path = repo_root / name
        if not path.is_file() or sha256_bytes(path.read_bytes()) != expected:
            return False, f"frozen source changed or missing: {name}"
    return True, "freeze hashes and split manifest match"
