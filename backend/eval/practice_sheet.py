"""Local feedback on completed dev annotations against the author's draft."""

from __future__ import annotations

import json
import re
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from .annotate_helper import _annotation_differences, _read_sheet, _roster
from .dataset import draft_pairs, load_json, verify_freeze
from .scoring import STATUSES, _citation_valid, _norm, _source_side

MATCH = "相符"
DIFFER = "有差異"
NOT_COMPARABLE = "不可比較"

# CONSISTENT and COMPARABLE_DIFFERENCE are alternatives at the last step.
STATUS_STEPS = {
    "INSUFFICIENT_OR_UNCERTAIN": 0,
    "ONE_SIDED": 1,
    "NOT_DIRECTLY_COMPARABLE": 2,
    "CONSISTENT": 3,
    "COMPARABLE_DIFFERENCE": 3,
}
STATUS_RULES = (
    "先檢查原文、附件與引文是否可讀可驗，關鍵未知或雙邊未載明時保留資訊不足。",
    "確認兩份提供範圍都可檢查，再判斷是否只有一側載明。",
    "雙側可讀時，先核對類別、幣別、期間、稅基、模態及共同適用條件。",
    "可比前提成立後，再判斷數量、收取方式或明示義務相符或有差異。",
)
ALIGNMENT_RULE = "〈標註單位與對齊〉，先找招募錨點，再連結同一主張的契約證據。"
EVIDENCE_RULE = "〈資料身分與標註邊界〉，逐字核對文件、段落及引文位置。"
CONDITION_RULE = "〈五態（互斥）〉，先核對期間、模態與適用條件，不補原文未明示的資訊。"
FIELD_RULES = {
    "alignment_kind": ALIGNMENT_RULE,
    "evidence_sides": ALIGNMENT_RULE,
    "evidence_spans": EVIDENCE_RULE,
    "condition_key": CONDITION_RULE,
    "conditions": CONDITION_RULE,
    "quantity": CONDITION_RULE,
    "importance": "〈五態（互斥）〉，依事先固定的定義判斷重要性。",
}


def _match(left: Any, right: Any) -> str:
    return MATCH if left == right else DIFFER


def _condition_key(left: str, right: Any) -> str:
    keys = [_norm(value) for value in (left, right) if isinstance(value, str)]
    if len(keys) != 2 or any(key in ("", "unknown") for key in keys):
        return NOT_COMPARABLE
    return _match(*keys)


def _conditions(left: Any, right: Any) -> str:
    # The v2 author's free-text applicability is shown alongside condition_key.
    # It cannot be matched to a CSV condition with an explicit kind and side.
    if isinstance(left, list) and isinstance(right, list):
        return _match(
            sorted(json.dumps(row, sort_keys=True) for row in left),
            sorted(json.dumps(row, sort_keys=True) for row in right),
        )
    return NOT_COMPARABLE


def _quantity_format(quantity: dict[str, Any]) -> str | None:
    kind = quantity.get("kind")
    if kind == "text":
        return "text"
    if kind in ("exact", "min", "max", "range"):
        return "numeric"
    return None


def _numeric_values(quantity: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(quantity)
    for key in ("value", "lower", "upper"):
        if key in quantity:
            normalized[key] = Decimal(str(quantity[key]))
    period = quantity.get("period")
    if isinstance(period, dict) and "count" in period:
        normalized["period"] = {**period, "count": Decimal(str(period["count"]))}
    return normalized


def _quantity(left: Any, right: Any) -> str:
    if not isinstance(left, dict) or not isinstance(right, dict):
        return NOT_COMPARABLE
    # Compare equal scopes, with known entries in the same representation.
    if left.keys() and left.keys() <= {"A", "C"} and left.keys() == right.keys():
        comparisons: list[str] = []
        for side, entries in left.items():
            reference = right[side]
            if (
                not isinstance(entries, list)
                or not isinstance(reference, list)
                or len(entries) != len(reference)
            ):
                return NOT_COMPARABLE
            comparisons.extend(
                _quantity(entry, expected)
                for entry, expected in zip(entries, reference, strict=True)
            )
        if not comparisons or NOT_COMPARABLE in comparisons:
            return NOT_COMPARABLE
        return DIFFER if DIFFER in comparisons else MATCH
    form = _quantity_format(left)
    if form is None or form != _quantity_format(right):
        return NOT_COMPARABLE
    if form == "numeric":
        try:
            return _match(_numeric_values(left), _numeric_values(right))
        except InvalidOperation:
            return NOT_COMPARABLE
    return _match(left, right)


def _overlap(
    typed: dict[str, Any], reference: dict[str, Any], pair: dict[str, Any]
) -> bool:
    return (
        _source_side(typed["document_id"], pair)
        == _source_side(reference["document_id"], pair)
        and typed["paragraph_id"] == reference["paragraph_id"]
        and typed["start_char"] < reference["end_char"]
        and reference["start_char"] < typed["end_char"]
    )


def _code(value: Any) -> str:
    if value is None or value == []:
        return "（無）"
    contents = (
        value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    )
    contents = contents.replace("\r", r"\r").replace("\n", r"\n")
    fence = "`" * (
        max((len(run) for run in re.findall(r"`+", contents)), default=0) + 1
    )
    return f"{fence} {contents.replace('|', r'\|')} {fence}"


def _quote(span: dict[str, Any]) -> str:
    return (
        f"{span['paragraph_id']} [{span['start_char']}, {span['end_char']}) "
        f"{_code(span['quote'])}"
    )


def _unit_feedback(
    row: dict[str, Any], reference: dict[str, Any], pair: dict[str, Any]
) -> tuple[list[str], dict[str, str]]:
    typed_spans = row["evidence_spans"]
    ref_spans = reference["evidence_spans"]
    typed_sides = sorted({s["paragraph_id"][0] for s in typed_spans})
    ref_sides = sorted({s["paragraph_id"][0] for s in ref_spans})
    quote_results = [
        MATCH if any(_overlap(span, r, pair) for r in ref_spans) else DIFFER
        for span in typed_spans
    ]
    evidence_result = (
        DIFFER
        if DIFFER in quote_results or (ref_spans and not typed_spans)
        else MATCH
        if typed_spans
        else NOT_COMPARABLE
    )
    comparisons = {
        "status": _match(row["status"], reference["status"]),
        "alignment_kind": _match(row["alignment_kind"], reference["alignment_kind"]),
        "evidence_sides": _match(typed_sides, ref_sides),
        "evidence_spans": evidence_result,
        "condition_key": _condition_key(
            row["condition_key"], reference.get("condition_key")
        ),
        "conditions": _conditions(row["conditions"], reference.get("conditions")),
        "quantity": _quantity(row["quantity"], reference.get("quantity")),
        "importance": _match(row["importance"], reference["importance"]),
    }
    lines = [
        f"#### {_code(reference['unit_id'])} · {_code(reference['topic'])}",
        "",
        "| 欄位 | 對照結果 | 你的作答 | 作者草稿值 |",
        "|---|---|---|---|",
    ]
    for field, result in comparisons.items():
        if field == "evidence_spans":
            typed_value, ref_value = "見下方", "見下方"
        elif field == "evidence_sides":
            typed_value, ref_value = _code(typed_sides), _code(ref_sides)
        elif field in ("condition_key", "conditions", "quantity"):
            typed_value, ref_value = "見原作答表", _code(reference.get(field))
        else:
            typed_value, ref_value = _code(row[field]), _code(reference[field])
        lines.append(f"| `{field}` | {result} | {typed_value} | {ref_value} |")
    lines.extend(["", "**你的引文**", ""])
    lines.extend(
        f"- {verdict}。{_quote(span)}"
        for span, verdict in zip(typed_spans, quote_results, strict=True)
    )
    if not typed_spans:
        lines.append("（無）")
    lines.extend(["", "**作者草稿引文**", ""])
    lines.extend(f"- {_quote(span)}" for span in ref_spans)
    if not ref_spans:
        lines.append("（無）")
    lines.append("")
    return lines, comparisons


def _read_practice(
    path: Path, dataset: Path, freeze: Path, roster: dict[str, dict[str, Any]]
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    sheet, rows = _read_sheet(path, None, dataset, freeze, roster, "dev")
    if sheet.get("schema_version") != 2 or sheet.get("review_status") != (
        "completed_independent_sheet"
    ):
        raise ValueError("請使用 import-annotation-sheet 匯入完成的 v2 dev 標註表")
    return sheet, rows


def check_practice_sheet(
    dataset_path: Path,
    freeze_path: Path,
    sheet_path: Path,
    output: Path,
    *,
    other_path: Path | None = None,
) -> None:
    if output.exists() or output.is_symlink():
        raise FileExistsError("回饋報告已存在，請指定新路徑")
    ok, reason = verify_freeze(dataset_path, freeze_path)
    if not ok:
        raise ValueError(reason)
    dataset = load_json(dataset_path)
    roster = _roster(dataset, "dev")
    if not roster:
        raise ValueError("資料集沒有 dev 練習題")
    sheet, rows = _read_practice(sheet_path, dataset_path, freeze_path, roster)
    other_rows = None
    if other_path is not None:
        other, other_rows = _read_practice(
            other_path, dataset_path, freeze_path, roster
        )
        if sheet["annotator_id"].strip() == other["annotator_id"].strip():
            raise ValueError("--other 須使用另一位標註者的作答表")

    totals = {field: Counter[str]() for field in ("status", *FIELD_RULES)}
    differences: Counter[tuple[str, str]] = Counter()
    details = []
    for pair in draft_pairs(dataset, set(roster)):
        original = roster[pair["pair_id"]]
        references = {unit["unit_id"]: unit for unit in pair["units"]}
        if len(references) != len(pair["units"]) or references.keys() != {
            task["unit_id"] for task in original["annotation_tasks"]
        }:
            raise ValueError("dev 作者草稿與練習題清單不同")
        for task in original["annotation_tasks"]:
            key = task["unit_id"]
            ref, row = references[key], rows[key]
            if (
                ref["topic"] != task["topic"]
                or ref["status"] not in STATUSES
                or any(
                    not _citation_valid(original, span)
                    for span in ref["evidence_spans"]
                )
            ):
                raise ValueError(f"{key} 的 dev 作者草稿內容或引文綁定有誤")
            unit_lines, judgments = _unit_feedback(row, ref, original)
            details.extend(unit_lines)
            for field, outcome in judgments.items():
                totals[field][outcome] += 1
                if outcome == DIFFER and field == "status":
                    a, b = row["status"], ref["status"]
                    step = min(STATUS_STEPS[a], STATUS_STEPS[b])
                    differences[
                        (
                            f"`status`（作答 `{a}`，草稿 `{b}`）",
                            f"〈五態（互斥）〉第 {step + 1} 步。{STATUS_RULES[step]}",
                        )
                    ] += 1
                elif outcome == DIFFER:
                    differences[(f"`{field}`", FIELD_RULES[field])] += 1

    lines = [
        "# dev 標註練習回饋",
        "",
        f"共 {len(roster)} 組 dev 文件、{len(rows)} 題。",
        "",
        "## 作者草稿參考（非人核標準答案，可能有錯）",
        "",
        "逐題回看原文。相符數以可比較題數為分母，0/0 表示沒有可比題。引文重疊只表示位置有交集，"
        "仍需確認語意是否支持判讀。條件摘要只比較文字，請和老師核對意思相同的改寫。",
        "",
        "| 欄位 | 相符 n/N | 有差異 | 不可比較 |",
        "|---|---:|---:|---:|",
    ]
    for field, counts in totals.items():
        compared = counts[MATCH] + counts[DIFFER]
        lines.append(
            f"| `{field}` | {counts[MATCH]}/{compared} | {counts[DIFFER]} | {counts[NOT_COMPARABLE]} |"
        )
    lines.extend(["", "### 常見差異與手冊複習重點", ""])
    if not differences:
        lines.append("這次可比較的欄位均與作者草稿相符。")
    for (label, rule), count in differences.most_common(5):
        lines.append(f"- {label}（{count} 題）。重讀手冊{rule}")
    lines.append("")
    lines.extend(["### 逐題回饋", "", *details])
    if other_rows is not None:
        differing = _annotation_differences(rows, other_rows)
        agreed = len(rows) - sum("status" in fields for fields in differing.values())
        lines.extend(
            [
                "## 兩位標註者的原始一致率",
                "",
                f"`status` 一致 {agreed}/{len(rows)}。"
                "A 為 `--sheet`，B 為 `--other`。一致率只描述兩份練習作答。",
                "",
            ]
        )
        if differing:
            lines.extend(
                ["| 題號 | A 的 status | B 的 status | 分歧欄位 |", "|---|---|---|---|"]
            )
            lines.extend(
                f"| {_code(key)} | {_code(rows[key]['status'])} | "
                f"{_code(other_rows[key]['status'])} | {', '.join(_code(field) for field in fields)} |"
                for key, fields in differing.items()
            )
        else:
            lines.append("兩份作答的受比較欄位均相符。")
        lines.append("")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
