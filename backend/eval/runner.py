"""V0/V1/V2 orchestration with shared V1/V2 extraction and honest run records."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

from .dataset import load_json, validate_payload, verify_freeze, verify_reproducible


def _dump(obj: Any) -> Any:
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    if hasattr(obj, "dict"):
        return obj.dict()
    if not isinstance(obj, type) and getattr(type(obj), "__dataclass_fields__", None):
        return {key: _dump(value) for key, value in vars(obj).items()}
    return obj


def _get(obj: Any, field: str) -> Any:
    return obj.get(field) if isinstance(obj, dict) else getattr(obj, field)


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git_commit() -> str | None:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).resolve().parents[2],
            check=True,
            capture_output=True,
            text=True,
            timeout=3,
        )
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def _git_dirty() -> bool | None:
    try:
        result = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=Path(__file__).resolve().parents[2],
            check=True,
            capture_output=True,
            text=True,
            timeout=3,
        )
        return bool(result.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        return None


def _request(pair: dict[str, Any], mode: str):
    from app.models import CompareRequest, DocumentInput, Mode

    docs = [
        DocumentInput(
            role=d["role"],
            text=d["text"],
            language=d.get("language", "en"),
            scope="full",
            missing_attachment=bool(
                pair.get("conditions", {}).get("missing_attachment", False)
                and d["role"] == "advertisement"
            ),
        )
        for d in pair["documents"]
    ]
    return CompareRequest(
        locale="en",
        same_job=True,
        topics=pair.get("selected_topics", ["income"]),
        documents=docs,
        mode=cast(Mode, mode),
        cloud_consent=mode == "live",
    )


def _provider(name: str | None, mode: str, split: str, authorize_live: bool):
    if mode == "local":
        if name is not None or authorize_live:
            raise PermissionError(
                "local mode cannot load a model provider or live authorization"
            )
        return None
    if mode == "fixture_replay":
        if name is not None or authorize_live:
            raise PermissionError("fixture replay cannot load a model provider")
        return None
    if mode != "live" or not authorize_live:
        raise PermissionError("live mode requires explicit --authorize-live")
    if name == "codex_cli":
        if split != "dev":
            raise PermissionError(
                "Codex CLI is allowed only for synthetic dev exploration"
            )
        executable = shutil.which("codex")
        if not executable:
            raise ValueError("Codex CLI executable is unavailable")
        from app.providers.codex_cli import CodexCLIProvider

        return CodexCLIProvider(synthetic_only=True, executable=executable)
    if name == "openai":
        from app.providers.openai import OpenAIProvider, ProviderConfig

        config = ProviderConfig.from_env()
        if (
            config.provider != "openai"
            or not config.model
            or not os.getenv("OPENAI_API_KEY")
        ):
            raise PermissionError(
                "OpenAI live mode requires configured provider, model, and API key"
            )
        return OpenAIProvider(config)
    raise PermissionError("live provider must be exactly 'codex_cli' or 'openai'")


def _normalized(judgment: Any) -> dict[str, Any]:
    data = _dump(judgment)
    units = data.get("units", []) if isinstance(data, dict) else []
    return {
        "units": [
            {
                "unit_id": u.get("unit_id"),
                "topic": u.get("topic"),
                "subtype": u.get("subtype"),
                "condition_key": u.get("condition_key"),
                "anchor_claim_id": u.get("anchor_claim_id"),
                "contract_claim_ids": u.get("contract_claim_ids", []),
                "status": u.get("status"),
                "reason_codes": u.get("reason_codes", []),
                "evidence_spans": u.get("evidence_spans", []),
            }
            for u in units
        ]
    }


async def run_pair(
    pair: dict[str, Any], variants: list[str], provider: Any, mode: str
) -> dict[str, Any]:
    from app.ingest import ingest_pair
    from app.models import Mode

    request = _request(pair, mode)
    documents = ingest_pair(request)
    extraction_result = None
    extraction_error = None
    if any(v in variants for v in ("v1", "v2")):
        try:
            if provider is not None:
                extraction_result = await provider.extract(request, documents)
            else:
                from app.local_extract import extract_local

                extraction = extract_local(request, documents)
                extraction_result = SimpleNamespace(
                    extraction=extraction,
                    metadata={
                        "provider": "local_rules",
                        "mode": "local",
                        "model_id": None,
                        "prompt_version": None,
                    },
                    raw_output=_dump(extraction),
                )
        except Exception as exc:
            extraction_error = {"status": "failed", "error_type": type(exc).__name__}
    runs: dict[str, Any] = {}
    for variant in variants:
        started = time.monotonic()
        metadata = None
        try:
            if variant == "v0":
                if provider is None:
                    raise RuntimeError("no_local_v0_baseline")
                result = await provider.direct_compare(request, documents)
                judgment, metadata, raw = (
                    result.judgment,
                    result.metadata,
                    result.raw_output,
                )
                normalized = _normalized(judgment)
            elif variant == "v1":
                if provider is None:
                    raise RuntimeError("no_local_v1_judge")
                if extraction_result is None:
                    raise RuntimeError("shared_extraction_failed")
                result = await provider.judge_structured(
                    request, documents, extraction_result.extraction
                )
                judgment, metadata, raw = (
                    result.judgment,
                    result.metadata,
                    result.raw_output,
                )
                normalized = _normalized(judgment)
            elif variant == "v2":
                if extraction_result is None:
                    raise RuntimeError("shared_extraction_failed")
                from app.engine import analyze

                meta = extraction_result.metadata
                get_meta = (
                    meta.get
                    if isinstance(meta, dict)
                    else lambda key, default=None: getattr(meta, key, default)
                )
                response = analyze(
                    request,
                    documents,
                    extraction_result.extraction,
                    mode=cast(Mode, mode),
                    model_id=get_meta("actual_model") or get_meta("model_id"),
                    prompt_version=get_meta("prompt_version"),
                )
                normalized = {"units": [_dump(u) for u in response.units]}
                raw = _dump(response)
                metadata = extraction_result.metadata
            else:
                raise ValueError(f"unknown variant {variant}")
            runs[variant] = {
                "status": "completed",
                "output": normalized,
                "raw_output": _dump(raw),
                "metadata": _dump(metadata),
                "latency_ms": round((time.monotonic() - started) * 1000),
            }
        except Exception as exc:
            # Error class only: never persist exception text that may contain inputs/secrets.
            runs[variant] = {
                "status": "failed",
                "error_type": type(exc).__name__,
                "latency_ms": round((time.monotonic() - started) * 1000),
            }
    shared = None
    if extraction_result is not None:
        raw = _get(extraction_result, "raw_output")
        shared = {
            "extraction": _dump(_get(extraction_result, "extraction")),
            "metadata": _dump(_get(extraction_result, "metadata")),
            "raw_output": _dump(raw),
            "raw_output_sha256": _digest(
                json.dumps(
                    raw, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ).encode("utf-8")
            ),
        }
    return {
        "pair_id": pair["pair_id"],
        "runs": runs,
        "shared_extraction": shared,
        "shared_extraction_error": extraction_error,
    }


async def run_dataset(
    dataset_path: Path,
    freeze_path: Path,
    split: str,
    variants: list[str],
    mode: str,
    provider_module: str | None,
    output_path: Path,
    gold_path: Path | None = None,
    pair_ids: list[str] | None = None,
    authorize_live: bool = False,
    replay_path: Path | None = None,
    reference: str = "gold",
) -> dict[str, Any]:
    if reference not in {"gold", "author_draft"}:
        raise ValueError("reference must be gold or author_draft")
    if reference == "author_draft" and split != "candidate_test":
        raise ValueError("author_draft reference applies only to candidate_test")
    if mode not in {"local", "live", "fixture_replay"}:
        raise ValueError("mode must be local, live, or fixture_replay")
    if split not in {"dev", "candidate_test"}:
        raise ValueError("split must be dev or candidate_test")
    if (
        not variants
        or len(set(variants)) != len(variants)
        or any(v not in {"v0", "v1", "v2"} for v in variants)
    ):
        raise ValueError("variants must be a non-empty unique subset of V0/V1/V2")
    if mode == "local" and variants != ["v2"]:
        raise PermissionError(
            "local mode runs V2 only; V0/V1 require an explicitly selected live provider"
        )
    ok, reason = verify_freeze(dataset_path, freeze_path)
    if not ok:
        raise ValueError(reason)
    if output_path.exists():
        raise FileExistsError(
            "run output already exists; preserve it and use a new run path"
        )

    payload = load_json(dataset_path)
    data_errors = validate_payload(payload)
    if data_errors:
        raise ValueError("dataset validation failed: " + "; ".join(data_errors))
    if not verify_reproducible(payload):
        raise ValueError(
            "run requires the exact reproducibly generated synthetic dataset"
        )
    pairs = [p for p in payload["pairs"] if p["split"] == split]
    if pair_ids:
        if split != "dev":
            raise PermissionError("pair selection is available only for dev")
        unknown = set(pair_ids) - {p["pair_id"] for p in pairs}
        if unknown:
            raise ValueError("unknown dev pair IDs: " + ", ".join(sorted(unknown)))
        selected = set(pair_ids)
        pairs = [p for p in pairs if p["pair_id"] in selected]
    if not pairs:
        raise ValueError(f"empty split {split}")

    if split == "candidate_test":
        if mode != "live" or provider_module != "openai" or not authorize_live:
            raise PermissionError(
                "candidate_test requires explicitly authorized direct OpenAI live mode"
            )
        if pair_ids:
            raise PermissionError(
                "candidate_test must include the complete frozen split"
            )
        if reference == "author_draft":
            # Held-out run scored later against the author's draft reference;
            # recorded as such and never presented as human-adjudicated gold.
            if gold_path:
                raise PermissionError("author_draft reference run takes no gold")
        else:
            if not gold_path:
                raise PermissionError("candidate_test requires human-adjudicated gold")
            from .scoring import validate_gold

            gold = load_json(gold_path)
            errors = validate_gold(gold, dataset_path, gold_path, freeze_path)
            if errors:
                raise PermissionError("candidate_test gate: " + "; ".join(errors))
        if set(variants) != {"v0", "v1", "v2"}:
            raise PermissionError(
                "candidate_test primary run must include V0, V1 and V2 together"
            )
    provider = _provider(provider_module, mode, split, authorize_live)
    replay_source: dict[str, Any] | None = None
    replay_source_hash: str | None = None
    replay_records: dict[str, dict[str, Any]] = {}
    if mode == "fixture_replay":
        if split != "dev":
            raise PermissionError("fixture replay is restricted to dev")
        if replay_path is None:
            raise ValueError("fixture_replay requires --replay with a saved run JSON")
        replay_source = load_json(replay_path)
        replay_source_hash = _digest(replay_path.read_bytes())
        if replay_source.get("dataset_sha256") != _digest(dataset_path.read_bytes()):
            raise ValueError("saved replay was produced from a different dataset hash")
        if replay_source.get("freeze_sha256") != _digest(freeze_path.read_bytes()):
            raise ValueError(
                "saved replay was produced under a different freeze manifest"
            )
        if replay_source.get("split") != "dev":
            raise ValueError("saved replay must be a dev run")
        source_records = {
            record.get("pair_id"): record for record in replay_source.get("records", [])
        }
        for pair in pairs:
            source_record = source_records.get(pair["pair_id"])
            if source_record is None:
                raise ValueError(
                    f"saved replay does not contain selected pair {pair['pair_id']}"
                )
            source_runs = source_record.get("runs", {})
            for variant in variants:
                old_run = source_runs.get(variant)
                if not isinstance(old_run, dict) or old_run.get("status") not in {
                    "completed",
                    "failed",
                }:
                    raise ValueError(
                        f"saved replay lacks compatible {variant} result for {pair['pair_id']}"
                    )
                if old_run.get("status") == "completed":
                    saved_output = old_run.get("output")
                    if not isinstance(saved_output, dict) or not isinstance(
                        saved_output.get("units"), list
                    ):
                        raise ValueError(
                            f"saved replay has malformed {variant} output for {pair['pair_id']}"
                        )
            if any(variant in variants for variant in ("v1", "v2")):
                shared = source_record.get("shared_extraction")
                if any(
                    source_runs[v].get("status") == "completed"
                    for v in ("v1", "v2")
                    if v in variants
                ):
                    if not isinstance(shared, dict) or not isinstance(
                        shared.get("raw_output"), dict
                    ):
                        raise ValueError(
                            f"saved replay lacks shared extraction for {pair['pair_id']}"
                        )
                    shared_hash = _digest(
                        json.dumps(
                            shared["raw_output"],
                            ensure_ascii=False,
                            sort_keys=True,
                            separators=(",", ":"),
                        ).encode("utf-8")
                    )
                    if shared.get("raw_output_sha256") != shared_hash:
                        raise ValueError(
                            f"saved replay extraction hash mismatch for {pair['pair_id']}"
                        )
            replay_records[pair["pair_id"]] = source_record

    candidate_lock_path = None
    if split == "candidate_test":
        if reference == "gold" and gold_path is None:
            raise PermissionError(
                "candidate_test gold is required before freeze lock creation"
            )
        lock_key = _digest(
            dataset_path.read_bytes()
            + (gold_path.read_bytes() if gold_path else b"author_draft")
            + freeze_path.read_bytes()
        )
        prefix = (
            "candidate-test" if reference == "gold" else "candidate-test-author-draft"
        )
        lock_path = Path("eval/runs/private") / f"{prefix}-{lock_key}.started"
        candidate_lock_path = lock_path
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with lock_path.open("x", encoding="utf-8") as lock:
                lock.write(
                    json.dumps(
                        {
                            "status": "started",
                            "lock_key": lock_key,
                            "at_utc": datetime.now(timezone.utc).isoformat(),
                            "output_path": str(output_path),
                        }
                    )
                )
        except FileExistsError:
            raise PermissionError(
                "candidate_test already attempted for this frozen dataset/gold; retain the first run and create a new, explicitly versioned dataset/gold if correction is justified"
            ) from None

    started_at = datetime.now(timezone.utc).isoformat()
    records = []
    for pair in pairs:
        if mode == "fixture_replay":
            source_record = replay_records[pair["pair_id"]]
            copied = json.loads(json.dumps(source_record, ensure_ascii=False))
            copied["runs"] = {variant: copied["runs"][variant] for variant in variants}
            for result in copied["runs"].values():
                result["replayed_from_run_id"] = (
                    replay_source.get("run_id") if replay_source else None
                )
            records.append(copied)
        else:
            records.append(await run_pair(pair, variants, provider, mode))
    manifest = {
        "run_id": str(uuid.uuid4()),
        "started_at_utc": started_at,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "split": split,
        "mode": mode,
        "variants": variants,
        "dataset_sha256": _digest(dataset_path.read_bytes()),
        "freeze_sha256": _digest(freeze_path.read_bytes()),
        "python": sys.version,
        "platform": platform.platform(),
        "git_commit": _git_commit(),
        "git_dirty": _git_dirty(),
        "provider_module": provider_module
        or (
            "saved_run_replay"
            if mode == "fixture_replay"
            else "local_rules"
            if mode == "local"
            else None
        ),
        "replay_source_sha256": replay_source_hash,
        "candidate_test_lock": str(candidate_lock_path)
        if candidate_lock_path
        else None,
        "reference": reference,
        "records": records,
        "scoring_status": "not_scored; requires human-adjudicated gold and frozen test"
        if reference == "gold"
        else "not_scored; held-out candidate_test for author-draft reference scoring",
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )
    return manifest
