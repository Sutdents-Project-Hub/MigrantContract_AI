"""Plain Markdown and CSV summaries; emits no charts or implied significance."""

from __future__ import annotations

import csv
import json
from pathlib import Path


def write_report(score_path: Path, markdown_path: Path, csv_path: Path) -> None:
    result = json.loads(score_path.read_text(encoding="utf-8"))
    rows = []
    for variant, report in result.get("variants", {}).items():
        for name, metric in report.get("metrics", {}).items():
            rows.append(
                {
                    "variant": variant,
                    "metric": name,
                    "numerator": metric.get("numerator", ""),
                    "denominator": metric.get("denominator", ""),
                    "value": metric.get("value"),
                }
            )
        for label, metric in report.get("per_class", {}).items():
            for name in ("support", "predicted", "precision", "recall", "f1"):
                rows.append(
                    {
                        "variant": variant,
                        "metric": f"{label}.{name}",
                        "numerator": "",
                        "denominator": "",
                        "value": metric.get(name),
                    }
                )
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f, fieldnames=["variant", "metric", "numerator", "denominator", "value"]
        )
        writer.writeheader()
        writer.writerows(rows)
    lines = [
        "# Evaluation report",
        "",
        "This report summarizes only the scored frozen run in the linked JSON artifact. Ratios include explicit numerator/denominator; N/A means no estimable denominator.",
        "",
    ]
    for variant, report in result.get("variants", {}).items():
        execution = result.get("execution", {}).get(variant, {})
        execution_text = (
            f"Pair runs: {execution.get('pairs_completed', 'N/A')}/{execution.get('pairs_attempted', 'N/A')} completed; {execution.get('pairs_failed', 'N/A')} failed. "
            if execution
            else ""
        )
        lines.extend(
            [
                f"## {variant.upper()}",
                "",
                execution_text
                + f"Gold units: {report.get('denominators', {}).get('gold_units', 0)}; matched: {report.get('denominators', {}).get('matched_units', 0)}; missing: {report.get('denominators', {}).get('missing_units', 0)}; extra: {report.get('denominators', {}).get('extra_units', 0)}.",
                "",
                "| Metric | Result |",
                "|---|---|",
            ]
        )
        for name, metric in report.get("metrics", {}).items():
            value = "N/A" if metric.get("value") is None else f"{metric['value']:.3f}"
            fraction = (
                f" ({metric['numerator']}/{metric['denominator']})"
                if "numerator" in metric
                else ""
            )
            lines.append(f"| {name} | {value}{fraction} |")
        matrix_columns = list(report["confusion_matrix"]["CONSISTENT"].keys())
        lines.extend(
            [
                "",
                "### Confusion matrix",
                "",
                "Gold \\ Predicted | " + " | ".join(matrix_columns),
                "|---|" + "---|" * len(matrix_columns),
            ]
        )
        for gold, cells in report.get("confusion_matrix", {}).items():
            lines.append(
                "| " + gold + " | " + " | ".join(str(v) for v in cells.values()) + " |"
            )
        lines.extend(["", "### Important misses and false reassurance", ""])
        misses = report.get("major_misses", [])
        if not misses:
            lines.append("No adjudicated important misses recorded.")
        else:
            for miss in misses:
                lines.append(
                    f"- **{miss.get('error_kind', 'miss')}** pair `{miss.get('pair_id')}`, unit `{miss.get('gold_unit_id', miss.get('unit_id'))}`; gold `{miss.get('gold_status', miss.get('status'))}`, predicted `{miss.get('predicted_status', 'MISSING')}`."
                )
                spans = miss.get("gold_evidence_spans", miss.get("evidence_spans", []))
                for span in spans:
                    quote = str(span.get("quote", "")).replace("\n", " ")
                    if quote:
                        lines.append(f"  - Gold evidence: “{quote}”")
                reasons = miss.get("gold_reason_codes", miss.get("reason_codes", []))
                if reasons:
                    lines.append("  - Gold reason codes: " + ", ".join(reasons))
        lines.append("")
        lines.append(
            "Complete matched/missing/extra unit details and reason-code audit are in the score JSON."
        )
        lines.append("")
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text("\n".join(lines), encoding="utf-8")
