"""Render reproducible SVG figures from an existing score artifact."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

VARIANTS = ("v0", "v1", "v2")
METRICS = (
    ("accuracy", "五態正確率"),
    ("macro_f1", "Macro-F1"),
    ("comparable_difference_precision", "可比差異精確率"),
    ("comparable_difference_recall", "可比差異召回率"),
    ("citation_location_presence", "引文定位有效率"),
    ("important_difference_miss_rate", "重大差異漏報率"),
    ("important_difference_false_reassurance_rate", "重大差異錯誤安心率"),
)
STATES = {
    "CONSISTENT": "一致",
    "ONE_SIDED": "僅單側",
    "NOT_DIRECTLY_COMPARABLE": "不可比",
    "COMPARABLE_DIFFERENCE": "可比差異",
    "INSUFFICIENT_OR_UNCERTAIN": "不足／不確定",
    "MISSING": "漏列",
    "EXTRA": "多報",
}
ERRORS = ("漏列", "多報", "配對後狀態誤判", "技術拒答")
COLORS = ("#295589", "#176d62", "#5c458c")
INK = "#132740"
SECONDARY = "#465a71"
RULE = "#e2e9ef"
WIDTH = 960


def _node(parent: ET.Element, tag: str, **attrs: Any) -> ET.Element:
    return ET.SubElement(
        parent, tag, {k.replace("_", "-"): str(v) for k, v in attrs.items()}
    )


def _label(
    parent: ET.Element,
    x: float,
    y: float,
    value: str,
    size: int = 17,
    *,
    fill: str = INK,
    align: str = "start",
    bold: bool = False,
) -> None:
    _node(
        parent,
        "text",
        x=x,
        y=y,
        fill=fill,
        font_size=size,
        text_anchor=align,
        font_weight=650 if bold else 400,
    ).text = value


def _rect(
    parent: ET.Element, x: float, y: int, width: float, height: int, fill: str
) -> None:
    _node(parent, "rect", x=x, y=y, width=width, height=height, rx=4, fill=fill)


def _figure(title: str, subtitle: str, height: int, status: str) -> ET.Element:
    root = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": f"0 0 {WIDTH} {height}",
            "width": str(WIDTH),
            "height": str(height),
            "font-family": "'Noto Sans TC', 'PingFang TC', 'Microsoft JhengHei', sans-serif",
            "role": "img",
            "aria-labelledby": "title description",
        },
    )
    _node(root, "title", id="title").text = title
    _node(
        root, "desc", id="description"
    ).text = f"{subtitle} | scoring_status = {status}"
    _rect(root, 0, 0, WIDTH, height, "#ffffff")
    _rect(root, 24, 20, WIDTH - 48, 113, "#f1f5f8")
    _label(root, 42, 58, title, 28, bold=True)
    _label(root, 42, 86, subtitle, 16, fill=SECONDARY)
    status_label = (
        "正式評測｜人工裁決標註"
        if status == "human_adjudicated_primary"
        else "探索／未確認為正式人工評測"
    )
    _label(root, 42, 112, status_label, 15, fill="#854421", bold=True)
    return root


def _count(value: Any) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("score chart expects non-negative integer counts")
    return value


def _metric(report: dict[str, Any] | None, name: str) -> tuple[float | None, str]:
    metric = report.get("metrics", {}).get(name) if report else None
    if metric is None:
        return None, "N/A"
    if name == "macro_f1":
        classes = _count(metric["classes"])
        value = metric.get("value")
        if not classes:
            return None, "N/A（0 類）"
        if type(value) not in (int, float) or not 0 <= value <= 1:
            raise ValueError("score chart received an invalid macro-F1")
        return float(value), f"{value:.1%}（{classes} 類）"
    numerator = _count(metric["numerator"])
    denominator = _count(metric["denominator"])
    if not denominator:
        if numerator:
            raise ValueError(
                "score chart received a non-zero numerator with zero denominator"
            )
        return None, "N/A（0/0）"
    if numerator > denominator:
        raise ValueError("score chart received a numerator larger than the denominator")
    ratio = numerator / denominator
    return ratio, f"{ratio:.1%}（{numerator}/{denominator}）"


def _comparison(reports: dict[str, Any], status: str) -> ET.Element:
    root = _figure(
        "V0／V1／V2 核心指標",
        "比例尺 0–100%；括號內顯示分子／分母，Macro-F1 顯示參與平均的類別數。",
        590,
        status,
    )
    for col, variant in enumerate(VARIANTS):
        x = 240 + col * 230
        title = (
            variant.upper() if variant in reports else f"{variant.upper()}（未執行）"
        )
        _label(root, x, 170, title, 18, fill=COLORS[col], bold=True)
    for row, (name, label) in enumerate(METRICS):
        top = 186 + row * 53
        _label(root, 42, top + 25, label, 17)
        for col, variant in enumerate(VARIANTS):
            x = 240 + col * 230
            value, caption = _metric(reports.get(variant), name)
            _label(
                root, x, top + 18, caption, 15, fill=SECONDARY if value is None else INK
            )
            if value is not None:
                _rect(root, x, top + 27, 190, 7, RULE)
                if value:
                    _rect(root, x, top + 27, round(value * 190, 2), 7, COLORS[col])
    return root


def _confusion(reports: dict[str, Any], status: str) -> ET.Element:
    panel_height = 330
    root = _figure(
        "五態混淆矩陣",
        "列為參考標註，欄為系統輸出；漏列與多報會保留。各組共用同一熱度尺度。",
        157 + panel_height * len(reports),
        status,
    )
    matrix_max = max(
        (
            _count(count)
            for report in reports.values()
            for columns in report["confusion_matrix"].values()
            for count in columns.values()
        ),
        default=0,
    )
    rows = [key for key in STATES if key != "MISSING"]
    for panel, (variant, report) in enumerate(reports.items()):
        top = 156 + panel * panel_height
        _label(root, 42, top + 20, variant.upper(), 20, bold=True)
        for col, label in enumerate(STATES.values()):
            _label(root, 228 + col * 105, top + 45, label, 14, align="middle")
        for row, key in enumerate(rows):
            y = top + 56 + row * 41
            _label(root, 42, y + 23, STATES[key], 16)
            for col, column in enumerate(STATES):
                value = _count(report["confusion_matrix"][key][column])
                level = value / matrix_max if matrix_max else 0
                fill = "#1d4e80" if level > 0.5 else "#c1d9ee" if value else "#f1f5f8"
                x = 178 + col * 105
                _rect(root, x, y, 100, 36, fill)
                _label(
                    root,
                    x + 50,
                    y + 24,
                    str(value),
                    16,
                    fill="#ffffff" if level > 0.5 else INK,
                    align="middle",
                    bold=bool(value),
                )
    return root


def _error_counts(report: dict[str, Any]) -> tuple[int, ...]:
    denominators = report["denominators"]
    return (
        _count(denominators["missing_units"]),
        _count(denominators["extra_units"]),
        sum(entry["kind"] == "status_mismatch" for entry in report["error_audit"]),
        _count(report["metrics"]["technical_refusal_units"]["numerator"]),
    )


def _errors(reports: dict[str, Any], status: str) -> ET.Element:
    root = _figure(
        "錯誤類型分布",
        "單位為條款核對項；技術拒答可與狀態誤判重疊，各類筆數不可相加。",
        570,
        status,
    )
    counts = {variant: _error_counts(report) for variant, report in reports.items()}
    upper = max(1, *(value for group in counts.values() for value in group))
    for col, variant in enumerate(VARIANTS):
        x = 240 + col * 230
        title = (
            variant.upper() if variant in reports else f"{variant.upper()}（未執行）"
        )
        _label(root, x, 170, title, 18, fill=COLORS[col], bold=True)
    for row, category in enumerate(ERRORS):
        y = 194 + 89 * row
        _label(root, 42, y + 22, category, bold=True)
        for col, variant in enumerate(VARIANTS):
            x = 240 + col * 230
            if variant not in counts:
                _label(root, x, y + 22, "N/A", 16, fill=SECONDARY)
                continue
            value = counts[variant][row]
            _label(root, x, y + 22, str(value), 16)
            _rect(root, x, y + 35, 190, 10, RULE)
            if value:
                _rect(root, x, y + 35, round(value * 190 / upper, 2), 10, COLORS[col])
    return root


def write_charts(score_path: Path, out_dir: Path) -> list[Path]:
    score = json.loads(score_path.read_text(encoding="utf-8"))
    if not isinstance(score, dict):
        raise ValueError("score chart requires a JSON object")
    status = score.get("scoring_status")
    variants = score.get("variants")
    if not isinstance(status, str) or not status.strip():
        raise ValueError("score chart requires a scoring_status")
    if (
        not isinstance(variants, dict)
        or not variants
        or set(variants).difference(VARIANTS)
        or any(not isinstance(report, dict) for report in variants.values())
    ):
        raise ValueError("score chart requires at least one supported scored variant")
    reports = {
        variant: variants[variant] for variant in VARIANTS if variant in variants
    }
    figures = {
        "variant-metrics.svg": _comparison(reports, status),
        "confusion-matrix.svg": _confusion(reports, status),
        "error-distribution.svg": _errors(reports, status),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    output: list[Path] = []
    for name, figure in figures.items():
        path = out_dir / name
        ET.indent(figure, space="  ")
        ET.ElementTree(figure).write(path, encoding="utf-8", xml_declaration=True)
        output.append(path)
    return output
