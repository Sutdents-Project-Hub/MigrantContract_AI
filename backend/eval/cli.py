"""Command line for reproducible research artifacts and fictional replays."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from app.models import Topic

from .capture import capture_replay
from .dataset import (
    draft_pairs,
    freeze,
    load_json,
    validate_payload,
    verify_freeze,
    verify_reproducible,
)
from .report import write_report
from .runner import run_dataset
from .scoring import score
from .synthetic import generate

DEFAULT_DATA = Path("eval/data/raw/synthetic-draft-v1.json")
DEFAULT_FREEZE = Path("eval/data/raw/synthetic-draft-v1.freeze.json")


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m backend.eval.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate-draft")
    gen.add_argument("--output", type=Path)
    gen.add_argument("--version", choices=["v1", "v2", "v3", "v4"], default="v1")
    gen.add_argument("--seed", type=int, default=20261127)
    val = sub.add_parser("validate-data")
    val.add_argument("--dataset", type=Path, default=DEFAULT_DATA)
    val.add_argument("--verify-reproducible", action="store_true")
    frz = sub.add_parser("freeze")
    frz.add_argument("--dataset", type=Path, default=DEFAULT_DATA)
    frz.add_argument("--output", type=Path, default=DEFAULT_FREEZE)
    frz.add_argument("--annotations", type=Path)
    run = sub.add_parser("run")
    run.add_argument("--dataset", type=Path, default=DEFAULT_DATA)
    run.add_argument("--freeze", type=Path, default=DEFAULT_FREEZE)
    run.add_argument("--split", choices=["dev", "candidate_test"], default="dev")
    run.add_argument(
        "--pair-id",
        action="append",
        help="select one or more dev pairs for exploratory work",
    )
    run.add_argument("--variant", choices=["v0", "v1", "v2", "all"], default="all")
    run.add_argument(
        "--mode", choices=["local", "live", "fixture_replay"], required=True
    )
    run.add_argument(
        "--provider",
        choices=["codex_cli", "openai"],
        help="explicit live provider; local and fixture replay use no model provider",
    )
    run.add_argument(
        "--authorize-live",
        action="store_true",
        help="explicitly authorize the OpenAI live provider",
    )
    run.add_argument("--gold", type=Path)
    run.add_argument(
        "--replay", type=Path, help="compatible saved dev run JSON for fixture_replay"
    )
    run.add_argument(
        "--reference",
        choices=["gold", "author_draft"],
        default="gold",
        help="candidate_test reference: human gold (default) or the author draft",
    )
    run.add_argument("--output", type=Path, required=True)
    capture = sub.add_parser(
        "capture-replay", help="capture a built-in fictional example"
    )
    capture.add_argument("--example", required=True)
    capture.add_argument("--topics", nargs="+", type=Topic, choices=list(Topic))
    capture.add_argument("--output", type=Path, required=True)
    capture.add_argument("--authorize-live", action="store_true")
    sc = sub.add_parser("score")
    sc.add_argument("--gold", type=Path)
    sc.add_argument("--runs", type=Path, required=True)
    sc.add_argument("--freeze", type=Path, required=True)
    sc.add_argument("--dataset", type=Path, required=True)
    sc.add_argument("--output", type=Path, required=True)
    sc.add_argument("--exploratory", action="store_true")
    sc.add_argument(
        "--author-draft-reference",
        action="store_true",
        help="score a held-out candidate_test author_draft run against the author draft",
    )
    rescore = sub.add_parser(
        "rescore-saved", help="score saved extractions offline with current V2 rules"
    )
    rescore.add_argument("--dataset", type=Path, required=True)
    rescore.add_argument("--runs", type=Path, required=True)
    rescore.add_argument("--split", choices=["dev", "candidate_test"], required=True)
    rescore.add_argument("--output", type=Path, required=True)
    rep = sub.add_parser("report")
    rep.add_argument("--scores", type=Path, required=True)
    rep.add_argument("--markdown", type=Path, required=True)
    rep.add_argument("--csv", type=Path, required=True)
    blind = sub.add_parser("prepare-blind-sheets")
    blind.add_argument("--dataset", type=Path, required=True)
    blind.add_argument("--freeze", type=Path, required=True)
    blind.add_argument("--out-dir", type=Path, required=True)
    blind.add_argument(
        "--split", choices=["dev", "candidate_test"], default="candidate_test"
    )
    for kind, source, identity in (
        ("annotation", "sheet", "annotator"),
        ("adjudication", "template", "adjudicator"),
    ):
        export_sheet = sub.add_parser(f"export-{kind}-sheet")
        export_sheet.add_argument(
            f"--{source}", dest="source", type=Path, required=True
        )
        export_sheet.add_argument("--out-dir", type=Path, required=True)
        import_sheet = sub.add_parser(f"import-{kind}-sheet")
        import_sheet.add_argument(
            f"--{source}", dest="source", type=Path, required=True
        )
        import_sheet.add_argument("--csv", type=Path, required=True)
        import_sheet.add_argument(f"--{identity}-id", dest="identity", required=True)
        import_sheet.add_argument(
            "--completed-by-human", action="store_true", required=True
        )
        import_sheet.add_argument(
            "--independence-attested", action="store_true", required=True
        )
        import_sheet.add_argument("--output", type=Path, required=True)
    practice = sub.add_parser(
        "check-practice-sheet", help="compare completed dev annotations with the draft"
    )
    practice.add_argument("--dataset", type=Path, required=True)
    practice.add_argument("--freeze", type=Path, required=True)
    practice.add_argument("--sheet", type=Path, required=True)
    practice.add_argument("--other", type=Path)
    practice.add_argument("--output", type=Path, required=True)
    merge = sub.add_parser("merge-annotations")
    merge.add_argument("--dataset", type=Path, required=True)
    merge.add_argument("--freeze", type=Path, required=True)
    merge.add_argument("--annotation-a", type=Path, required=True)
    merge.add_argument("--annotation-b", type=Path, required=True)
    merge.add_argument("--agreement-output", type=Path, required=True)
    merge.add_argument("--adjudication", type=Path)
    merge.add_argument("--gold-output", type=Path)
    merge.add_argument("--gold-freeze", type=Path)
    chart = sub.add_parser("chart")
    chart.add_argument("--scores", type=Path, required=True)
    chart.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "generate-draft":
            args.output = args.output or Path(
                f"eval/data/raw/synthetic-draft-{args.version}.json"
            )
            payload = generate(args.output, args.seed, version=args.version)
            print(
                json.dumps(
                    {
                        "pairs": len(payload["pairs"]),
                        "dev": sum(pair["split"] == "dev" for pair in payload["pairs"]),
                        "candidate_test": sum(
                            pair["split"] == "candidate_test"
                            for pair in payload["pairs"]
                        ),
                        "output": str(args.output),
                        "review_status": "synthetic_draft_not_gold",
                    },
                    ensure_ascii=False,
                )
            )
            return 0
        if args.command == "validate-data":
            payload = load_json(args.dataset)
            errors = validate_payload(payload)
            reproducible = (
                verify_reproducible(payload) if args.verify_reproducible else None
            )
            print(
                json.dumps(
                    {
                        "valid": not errors,
                        "errors": errors,
                        "reproducible": reproducible,
                    },
                    ensure_ascii=False,
                )
            )
            return 1 if errors or reproducible is False else 0
        if args.command == "freeze":
            manifest = freeze(args.dataset, args.output, args.annotations)
            print(json.dumps(manifest, ensure_ascii=False, indent=2))
            return 0
        if args.command == "run":
            variants = ["v0", "v1", "v2"] if args.variant == "all" else [args.variant]
            result = asyncio.run(
                run_dataset(
                    args.dataset,
                    args.freeze,
                    args.split,
                    variants,
                    args.mode,
                    args.provider,
                    args.output,
                    args.gold,
                    args.pair_id,
                    args.authorize_live,
                    args.replay,
                    args.reference,
                )
            )
            print(
                json.dumps(
                    {
                        "run_id": result["run_id"],
                        "records": len(result["records"]),
                        "output": str(args.output),
                        "scoring_status": result["scoring_status"],
                    },
                    ensure_ascii=False,
                )
            )
            return 0
        if args.command == "capture-replay":
            if args.output.exists() or args.output.is_symlink():
                raise FileExistsError("Capture output already exists")
            bundle = asyncio.run(
                capture_replay(args.example, args.topics, args.authorize_live)
            )
            _write_json(args.output, bundle)
            print(
                f"Captured {args.example} with {len(bundle['topics'])} topics and {len(bundle['direct_baseline']['judgment']['units'])} V0 rows."
            )
            return 0
        if args.command == "rescore-saved":
            from .rescore import rescore_saved

            print(rescore_saved(args.dataset, args.runs, args.split, args.output))
            return 0
        if args.command == "score":
            frozen, reason = verify_freeze(args.dataset, args.freeze)
            if not frozen:
                raise ValueError(reason)
            run_record = load_json(args.runs)
            dataset_payload = load_json(args.dataset)
            dataset_pairs = {p["pair_id"]: p for p in dataset_payload["pairs"]}
            digest = __import__("hashlib").sha256
            if (
                run_record.get("dataset_sha256")
                != digest(args.dataset.read_bytes()).hexdigest()
            ):
                raise ValueError("run dataset hash does not match --dataset")
            if (
                run_record.get("freeze_sha256")
                != digest(args.freeze.read_bytes()).hexdigest()
            ):
                raise ValueError("run freeze hash does not match --freeze")
            run_variants = run_record.get("variants")
            if (
                not isinstance(run_variants, list)
                or not run_variants
                or len(set(run_variants)) != len(run_variants)
                or any(variant not in {"v0", "v1", "v2"} for variant in run_variants)
            ):
                raise ValueError("run manifest has an invalid executed-variant list")
            records = run_record.get("records")
            if not isinstance(records, list) or not records:
                raise ValueError("run manifest has no records")
            record_ids = [record.get("pair_id") for record in records]
            if len(set(record_ids)) != len(record_ids):
                raise ValueError("run manifest repeats a pair")
            if any(
                not isinstance(record.get("runs"), dict)
                or any(variant not in record["runs"] for variant in run_variants)
                for record in records
            ):
                raise ValueError("run record is missing an executed variant result")
            if args.author_draft_reference:
                if (
                    run_record.get("split") != "candidate_test"
                    or run_record.get("reference") != "author_draft"
                ):
                    raise PermissionError(
                        "author-draft reference scoring needs a candidate_test author_draft run"
                    )
                if any(
                    dataset_pairs.get(pair_id, {}).get("split") != "candidate_test"
                    for pair_id in record_ids
                ):
                    raise PermissionError("run contains a non-candidate pair")
                if set(record_ids) != {
                    pair_id
                    for pair_id, pair in dataset_pairs.items()
                    if pair.get("split") == "candidate_test"
                }:
                    raise PermissionError(
                        "candidate-test run does not contain the complete frozen split"
                    )
                gold_pairs = draft_pairs(
                    dataset_payload, set(record_ids), split="candidate_test"
                )
                scoring_status = "held-out candidate_test scored against the author draft reference; not human-adjudicated"
            elif args.exploratory:
                if run_record.get("split") != "dev":
                    raise PermissionError("exploratory scoring is limited to dev")
                if any(
                    pair_id not in dataset_pairs
                    or dataset_pairs[pair_id].get("split") != "dev"
                    for pair_id in record_ids
                ):
                    raise PermissionError(
                        "exploratory run contains a non-dev or unknown pair"
                    )
                gold_pairs = draft_pairs(dataset_payload, set(record_ids))
                scoring_status = "exploratory synthetic draft hypotheses; not human gold and not a research result"
            else:
                if not args.gold:
                    raise PermissionError("primary scoring requires --gold")
                gold = load_json(args.gold)
                from .scoring import validate_gold

                gate_errors = validate_gold(gold, args.dataset, args.gold, args.freeze)
                if gate_errors:
                    raise PermissionError(
                        "primary scoring blocked: " + "; ".join(gate_errors)
                    )
                if run_record.get("split") != "candidate_test":
                    raise PermissionError(
                        "primary scoring accepts candidate_test runs only"
                    )
                if (
                    run_record.get("mode") != "live"
                    or run_record.get("provider_module") != "openai"
                    or set(run_variants) != {"v0", "v1", "v2"}
                    or not run_record.get("candidate_test_lock")
                    or not Path(run_record["candidate_test_lock"]).is_file()
                ):
                    raise PermissionError(
                        "primary score requires a locked, explicitly authorized direct OpenAI candidate-test run"
                    )
                expected_ids = {
                    pair_id
                    for pair_id, pair in dataset_pairs.items()
                    if pair.get("split") == "candidate_test"
                }
                if set(record_ids) != expected_ids:
                    raise PermissionError(
                        "candidate-test run does not contain the complete frozen split"
                    )
                gold_pairs = gold["pairs"]
                for gold_pair in gold_pairs:
                    if gold_pair.get("pair_id") in dataset_pairs:
                        gold_pair["documents"] = dataset_pairs[gold_pair["pair_id"]][
                            "documents"
                        ]
                scoring_status = "human_adjudicated_primary"
            results = []
            for record in records:
                variant_rows = []
                for variant in run_variants:
                    payload = record["runs"][variant]
                    if payload.get("status") != "completed":
                        variant_rows.append(
                            {
                                "pair_id": record["pair_id"],
                                "variant": variant,
                                "units": [],
                            }
                        )
                        continue
                    variant_rows.append(
                        {
                            "pair_id": record["pair_id"],
                            "variant": variant,
                            "units": payload.get("output", {}).get("units", []),
                        }
                    )
                results.extend(variant_rows)
            report = {
                "scoring_status": scoring_status,
                "gold_sha256": digest(args.gold.read_bytes()).hexdigest()
                if args.gold
                else None,
                "run_id": run_record.get("run_id"),
                "execution": {},
                "variants": {},
            }
            for variant in run_variants:
                pred = [
                    {"pair_id": row["pair_id"], "units": row["units"]}
                    for row in results
                    if row["variant"] == variant
                ]
                report["variants"][variant] = score(gold_pairs, pred)
                states = [
                    record.get("runs", {}).get(variant, {})
                    for record in run_record.get("records", [])
                ]
                report["execution"][variant] = {
                    "pairs_attempted": len(states),
                    "pairs_completed": sum(
                        s.get("status") == "completed" for s in states
                    ),
                    "pairs_failed": sum(s.get("status") != "completed" for s in states),
                    "failure_types": [
                        s.get("error_type")
                        for s in states
                        if s.get("status") != "completed"
                    ],
                }
            _write_json(args.output, report)
            print(
                json.dumps(
                    {"output": str(args.output), "scoring_status": scoring_status},
                    ensure_ascii=False,
                )
            )
            return 0
        if args.command == "report":
            if args.markdown.exists() or args.csv.exists():
                raise FileExistsError(
                    "report output exists; choose new versioned paths"
                )
            write_report(args.scores, args.markdown, args.csv)
            print(
                json.dumps(
                    {"markdown": str(args.markdown), "csv": str(args.csv)},
                    ensure_ascii=False,
                )
            )
            return 0
        if args.command == "prepare-blind-sheets":
            from .annotate_helper import prepare_blind_sheets

            paths = prepare_blind_sheets(
                args.dataset, args.freeze, args.out_dir, args.split
            )
            print(
                json.dumps(
                    {
                        "outputs": [str(path) for path in paths],
                        "review_status": "blank_independent_sheet",
                    }
                )
            )
            return 0
        if args.command in ("export-annotation-sheet", "export-adjudication-sheet"):
            from .annotation_csv import (
                export_adjudication_sheet,
                export_annotation_sheet,
            )

            export_sheet_csv = (
                export_annotation_sheet
                if args.command == "export-annotation-sheet"
                else export_adjudication_sheet
            )
            paths = export_sheet_csv(args.source, args.out_dir)
            print(
                json.dumps(
                    {"outputs": [str(path) for path in paths]}, ensure_ascii=False
                )
            )
            return 0
        if args.command in ("import-annotation-sheet", "import-adjudication-sheet"):
            from .annotation_csv import (
                import_adjudication_sheet,
                import_annotation_sheet,
            )

            import_sheet_csv = (
                import_annotation_sheet
                if args.command == "import-annotation-sheet"
                else import_adjudication_sheet
            )
            import_sheet_csv(
                args.source,
                args.csv,
                args.identity,
                args.output,
                completed_by_human=args.completed_by_human,
                independence_attested=args.independence_attested,
            )
            print(json.dumps({"output": str(args.output)}, ensure_ascii=False))
            return 0
        if args.command == "check-practice-sheet":
            from .practice_sheet import check_practice_sheet

            check_practice_sheet(
                args.dataset,
                args.freeze,
                args.sheet,
                args.output,
                other_path=args.other,
            )
            print(json.dumps({"output": str(args.output)}, ensure_ascii=False))
            return 0
        if args.command == "merge-annotations":
            from .annotate_helper import merge_annotations

            report = merge_annotations(
                args.dataset,
                args.freeze,
                args.annotation_a,
                args.annotation_b,
                args.agreement_output,
                adjudication_path=args.adjudication,
                gold_path=args.gold_output,
                gold_freeze_path=args.gold_freeze,
            )
            print(
                json.dumps(
                    {
                        "agreement_output": str(args.agreement_output),
                        "status_agreement": report["status_agreement"],
                        "gold_output": str(args.gold_output)
                        if args.gold_output
                        else None,
                    }
                )
            )
            return 0
        if args.command == "chart":
            from .charts import write_charts

            print(
                json.dumps(
                    {
                        "outputs": [
                            str(path)
                            for path in write_charts(args.scores, args.out_dir)
                        ]
                    }
                )
            )
            return 0
    except (ValueError, PermissionError, FileExistsError, KeyError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
