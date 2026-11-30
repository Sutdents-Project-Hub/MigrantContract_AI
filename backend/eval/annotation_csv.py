"""Local CSV exchange for independent annotation and third-person adjudication."""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, get_args

from app.models import Calculation, Condition, Topic
from app.render import DETAILS, TOPICS

from .annotate_helper import _paragraphs, _write_new
from .dataset import canonical_hash, load_json
from .scoring import STATUSES, validate_review_record

METADATA = (
    "pair_id / 文件組",
    "unit_id / 題號",
    "topic_en / 主題英文",
    "topic_zh / 主題中文",
    "sheet_binding / 來源綁定",
)
REVIEW_COLUMNS = ("A review / A 標註", "B review / B 標註")
FIELDS = {
    "status": "status / 五態",
    "alignment_kind": "alignment_kind / 錨點側別",
    "anchor_quote": "anchor_quote / 招募錨點及補充引文",
    "contract_quotes": "contract_quotes / 契約引文",
    "condition_key": "condition_key / 條件摘要",
    "conditions": "conditions / 條件",
    "quantity": "quantity / 數量",
    "allowed_operations": "allowed_operations / 允許運算",
    "importance": "importance / 重要性",
    "reason_codes": "reason_codes / 理由碼",
    "rationale": "rationale / 判讀理由",
    "read_every_paragraph": "read_every_paragraph / 我已閱讀兩份文件每一段",
    "resolved": "resolved / 我已完成本題裁決",
}
ALIGNMENTS = {
    "advertisement_anchor": "以招募文字為錨點",
    "contract_only": "只有契約有主張",
    "both_absent": "兩份文件都未載明",
}
IMPORTANCES = {"ordinary": "一般", "important": "重要"}
STATUS_LABELS = {
    "CONSISTENT": "一致",
    "ONE_SIDED": "單邊載明",
    "NOT_DIRECTLY_COMPARABLE": "不可直接比",
    "COMPARABLE_DIFFERENCE": "可比差異",
    "INSUFFICIENT_OR_UNCERTAIN": "資訊不足或不確定",
}
CONDITION_KINDS = get_args(Condition.__annotations__["kind"])
OPERATIONS = get_args(Calculation.__annotations__["operation"])
HASH_KEYS = ("dataset_sha256", "annotation_a_sha256", "annotation_b_sha256")
NUMBER = r"-?(?:0|[1-9][0-9]{0,13})(?:\.[0-9]{1,6})?"
QUANTITY_SUFFIX = (
    r"(?: (?P<unit>[A-Z]{3}|days|hours))?"
    rf"(?: per (?:(?P<count>{NUMBER}) )?(?P<period>days?|weeks?|months?|years?|contracts?))?"
)
NUMBER_QUANTITY = re.compile(rf"(?P<value>{NUMBER}){QUANTITY_SUFFIX}")
RANGE_QUANTITY = re.compile(
    rf"(?P<opening>\[|\() *(?P<lower>{NUMBER}) *, *(?P<upper>{NUMBER}) *(?P<closing>\]|\)){QUANTITY_SUFFIX}"
)
QUOTE_SEPARATOR = re.compile(r"\n\|\|\n")


@dataclass
class Task:
    pair: dict[str, Any]
    unit_id: str
    topic: Topic

    def metadata(self, binding: str) -> tuple[str, ...]:
        return (self.pair["pair_id"], self.unit_id, *TOPICS[self.topic], binding)


def _object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be a JSON object")
    return value


def _objects(value: Any, label: str) -> list[dict[str, Any]]:
    if not isinstance(value, list) or not value:
        raise ValueError(f"{label} must be a non-empty JSON list")
    return [_object(item, label) for item in value]


def _tasks(pairs: Any) -> list[Task]:
    tasks = []
    pair_ids: set[str] = set()
    unit_ids: set[str] = set()
    for pair in _objects(pairs, "pairs"):
        pair_id = pair["pair_id"]
        if not isinstance(pair_id, str) or not pair_id or pair_id in pair_ids:
            raise ValueError("pair IDs must be non-empty and unique")
        pair_ids.add(pair_id)
        documents = {}
        for document in _objects(pair["documents"], f"{pair_id} documents"):
            role = document.get("role")
            if role not in ("advertisement", "contract") or role in documents:
                raise ValueError(f"{pair_id}: expected one document per side")
            if not isinstance(document.get("text"), str):
                raise ValueError(f"{pair_id}: expected original document text")
            paragraphs = _paragraphs(document)
            if not paragraphs or document.get("paragraphs", paragraphs) != paragraphs:
                raise ValueError(f"{pair_id}: paragraph index differs from source text")
            documents[role] = {**document, "paragraphs": paragraphs}
        if len(documents) != 2:
            raise ValueError(f"{pair_id}: expected one document per side")
        source = {
            **pair,
            "documents": [documents[r] for r in ("advertisement", "contract")],
        }
        for unit in _objects(pair["units"], f"{pair_id} units"):
            unit_id, topic = unit["unit_id"], unit["topic"]
            if not isinstance(unit_id, str) or not unit_id or unit_id in unit_ids:
                raise ValueError(f"{pair_id}: unit IDs must be non-empty and unique")
            if not isinstance(topic, str) or topic not in TOPICS:
                raise ValueError(f"{pair_id}/{unit_id}: invalid topic")
            unit_ids.add(unit_id)
            tasks.append(Task(source, unit_id, Topic(topic)))
    return tasks


def _blank_sheet(path: Path) -> dict[str, Any]:
    sheet = _object(load_json(path), "blank independent sheet")
    if (
        sheet.get("schema_version") != 2
        or sheet.get("sheet_role") not in ("A", "B")
        or sheet.get("split") not in ("dev", "candidate_test")
        or sheet.get("review_status") != "blank_independent_sheet"
        or sheet.get("annotator_id") is not None
        or sheet.get("completed_by_human") is not False
        or sheet.get("independence_attested") is not False
    ):
        raise ValueError("use the original blank JSON from prepare-blind-sheets")
    _check_hashes(sheet, ("dataset_sha256", "freeze_sha256"))
    return sheet


def _check_hashes(source: dict[str, Any], keys: tuple[str, ...]) -> None:
    for key in keys:
        value = source.get(key)
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError(f"missing or invalid {key}")


def _template(
    path: Path,
) -> tuple[dict[str, Any], list[Task], dict[str, Any], list[str]]:
    report = _object(load_json(path), "adjudication template")
    template = _object(
        report.get("adjudication_template", report), "adjudication template"
    )
    if "spreadsheet_context" not in template:
        raise ValueError(
            "adjudication template lacks spreadsheet context; rerun merge-annotations"
        )
    _check_hashes(template, HASH_KEYS)
    context = _object(template["spreadsheet_context"], "spreadsheet context")
    tasks = _tasks(context["pairs"])
    unit_ids = {task.unit_id for task in tasks}
    decisions = _objects(template["units"], "adjudication units")
    reviews = _object(context["reviews"], "independent reviews")
    if (
        len(decisions) != len(tasks)
        or {str(decision.get("unit_id")) for decision in decisions} != unit_ids
        or set(reviews) != unit_ids
        or template.get("adjudicator_id") is not None
        or template.get("completed_by_human") is not False
        or template.get("independence_attested") is not False
        or any(
            row.get("resolved") is not False or row.get("resolution") is not None
            for row in decisions
        )
    ):
        raise ValueError(
            "use a complete, blank adjudication template from merge-annotations"
        )
    annotators = context.get("annotators")
    if (
        not isinstance(annotators, list)
        or len(annotators) != 2
        or not all(
            isinstance(identity, str) and identity.strip() for identity in annotators
        )
    ):
        raise ValueError("template lacks the two independent annotator identities")
    return template, tasks, reviews, annotators


def _field_names(adjudication: bool) -> tuple[str, ...]:
    return (
        tuple(FIELDS) if adjudication else tuple(k for k in FIELDS if k != "resolved")
    )


def _header(adjudication: bool) -> tuple[str, ...]:
    return (
        *METADATA,
        *(REVIEW_COLUMNS if adjudication else ()),
        *(FIELDS[key] for key in _field_names(adjudication)),
    )


def _review_details(value: Any, fields: set[str]) -> Any:
    if isinstance(value, dict):
        return {
            key: _review_details(item, fields)
            for key, item in value.items()
            if key in fields
        }
    if isinstance(value, list):
        return [_review_details(item, fields) for item in value]
    return value


def _review_summary(review: dict[str, Any]) -> str:
    detail_fields = {
        "conditions": {
            "A",
            "C",
            "side",
            "kind",
            "value",
            "applicability",
            *CONDITION_KINDS,
        },
        "quantity": {
            "A",
            "C",
            "kind",
            "value",
            "lower",
            "upper",
            "lower_inclusive",
            "upper_inclusive",
            "text",
            "currency",
            "unit",
            "period",
            "count",
            "advertisement_source",
            "contract_source",
        },
    }
    lines = []
    for key in (
        "status",
        "alignment_kind",
        "anchor_quote",
        "condition_key",
        "conditions",
        "quantity",
        "allowed_operations",
        "importance",
        "reason_codes",
        "rationale",
    ):
        value = review.get(key)
        if key in detail_fields:
            value = _review_details(value, detail_fields[key])
        display = (
            value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        )
        lines.append(f"{FIELDS[key]}：{display}")
    for key in ("anchor_claim_id", "contract_claim_ids"):
        if review.get(key):
            lines.append(f"{key}：{review[key]}")
    for span in (
        _objects(review["evidence_spans"], "evidence")
        if review["evidence_spans"]
        else []
    ):
        lines.append(f"{span['paragraph_id']}：{span['quote']}")
    inspected = _object(review["inspected_paragraph_ids"], "inspected paragraphs")
    lines.append(
        f"{FIELDS['read_every_paragraph']}："
        + ", ".join(inspected["A"] + inspected["C"])
    )
    return _newlines("\n".join(lines))


def _read_only(
    task: Task, binding: str, reviews: dict[str, Any] | None
) -> tuple[str, ...]:
    metadata = task.metadata(binding)
    if reviews is None:
        return metadata
    by_side = _object(reviews[task.unit_id], "independent reviews")
    return (
        *metadata,
        *(
            _review_summary(_object(by_side[side], f"{side} review"))
            for side in ("A", "B")
        ),
    )


def _documents(tasks: list[Task]) -> str:
    lines = ["# 原文與段落 Original documents", ""]
    for pair in {task.pair["pair_id"]: task.pair for task in tasks}.values():
        lines.extend([f"## {pair['pair_id']}", ""])
        for label, doc in zip(
            ("招募 Advertisement", "契約 Contract"), pair["documents"], strict=True
        ):
            lines.extend([f"### {label} · {doc['document_id']}", ""])
            for paragraph in doc["paragraphs"]:
                text = paragraph["text"]
                fence = "~" * max(
                    3, 1 + max((len(run) for run in re.findall(r"~+", text)), default=0)
                )
                lines.extend(
                    [f"**{paragraph['paragraph_id']}**", "", fence, text, fence, ""]
                )
    return "\n".join(lines)


def _guide(adjudication: bool) -> str:
    labels = {
        "status": "從下方五態選一個代碼。",
        "alignment_kind": "選一個錨點側別代碼。",
        "anchor_quote": "逐字貼上招募段落中的錨點。第一段是錨點，補充引文接在後面。契約獨有或兩側都未載明時留空。",
        "contract_quotes": "逐字貼上相關契約引文。沒有相關契約引文時留空。契約獨有時第一段為錨點。",
        "condition_key": "用短語概括適用條件。沒有條件填 `none`，資料不足填 `unknown`。",
        "conditions": "填 `kind=value; kind=value`，可加側別，如 `A.full_month=yes; C.probation=3 months`。沒有可記錄的條件填 `none`。",
        "quantity": "依下方數量語法輸入。資料不足或沒有數量填 `unknown`。",
        "allowed_operations": "以半形分號隔開允許的運算代碼。沒有可做的運算填 `none`。",
        "importance": "選 `ordinary`（一般）或 `important`（重要）。",
        "reason_codes": "以半形分號隔開理由碼。沒有可用代碼填 `none`，並在理由欄說明。",
        "rationale": "用自己的話說明判讀、適用條件與不確定性。",
        "read_every_paragraph": "親自讀完同組招募與契約的每一段才填 `yes`。尚未讀完請填 `no`，本列會暫緩匯入。",
        "resolved": "親自作出完整裁決後填 `yes`。尚未完成請填 `no`，本列會暫緩匯入。",
    }
    if adjudication:
        labels["rationale"] = (
            "說明你為何採納或修正標註，以及證據如何支持裁決。A／B 一致的題目也需完整作答。"
        )
    lines = [
        "# CSV 填寫指南",
        "",
        "以 UTF-8 CSV 開啟表格，將欄位設為純文字後編輯，再另存為逗號分隔的 UTF-8 CSV。保留原欄名、每一題及唯讀欄位。",
        "到 documents 檔讀同組的兩份文件。引文必須逐字對應單一段落，在該份文件只出現一次。若同一句重複，請擴大到能唯一定位的原文片段。",
        "在同一儲存格放多段引文時，兩段之間另起一行，只輸入 `||`，再換行貼下一段。空格、字形和標點要與原文相同。",
        "",
        "## 欄位",
        "",
        "- `pair_id` 文件組，`unit_id` 題號，`topic_en`／`topic_zh` 英中主題，`sheet_binding` 來源綁定，皆為唯讀。",
    ]
    if adjudication:
        lines.append(
            "- A／B review 是唯讀的人工作答。每題的裁決欄均須由第三位裁決者填寫。"
        )
    else:
        lines.append("- 各自作答並各自保管作業檔。")
    lines.extend(
        f"- **{FIELDS[key]}**。{labels[key]}" for key in _field_names(adjudication)
    )
    lines.extend(
        [
            "",
            "`advertisement_anchor` 需要招募錨點。`contract_only` 需要契約引文。雙側都未載明時填 `both_absent`、`INSUFFICIENT_OR_UNCERTAIN` 和 `BOTH_NOT_STATED`，兩個引文欄留空。判為一致、可比差異或不可直接比時，兩側都需要引文。",
            "",
            "## 數量 Quantity",
            "",
            "- `exact 34000 TWD per month`、`min 2 days per 7 days`、`max 48 hours per week`。",
            "- `range [34000, 36000] TWD per month`。用 `[`／`]` 表示含端點，用 `(`／`)` 表示不含端點。",
            "- `text 原文明示的非數字內容` 或 `unknown`。數字用半形小數點，省略千分位逗號。單位可省略或填三碼大寫幣別、`days`、`hours`。",
            "- 期間可省略，或寫 `per day`、`per week`、`per month`、`per year`、`per contract`。需要週期數量時用 `per 7 days` 的寫法。",
            "- 記錄兩側時，每行使用 `A: exact 34000 TWD per month` 或 `C: exact 33000 TWD per month`。A 是招募，C 是契約。可為同側再加一行，並在理由說明各數值適用的階段。",
            "",
            "## 允許的代碼",
            "",
            "- Status "
            + "、".join(f"`{token}`（{STATUS_LABELS[token]}）" for token in STATUSES),
            "- Alignment "
            + "、".join(f"`{token}`（{label}）" for token, label in ALIGNMENTS.items()),
            "- Condition " + "、".join(f"`{token}`" for token in CONDITION_KINDS),
            "- Operation " + "、".join(f"`{token}`" for token in OPERATIONS),
            "",
            "### 理由碼 Reason codes",
            "",
            *(
                f"- `{token}` {description[1]}"
                for token, description in DETAILS.items()
            ),
            "",
            "只由實際填答者本人執行匯入，使用自己的識別碼，並在確實獨立完成人工作業後親自提供兩個聲明旗標。",
            "",
        ]
    )
    return "\n".join(lines)


def _binding(source: dict[str, Any]) -> str:
    return "sha256:" + canonical_hash(source)


def _export(
    source: dict[str, Any],
    tasks: list[Task],
    path: Path,
    out_dir: Path,
    reviews: dict[str, Any] | None = None,
) -> list[Path]:
    adjudication = reviews is not None
    csv_name = "adjudication" if adjudication else "tasks"
    paths = [
        out_dir / f"{path.stem}-{suffix}"
        for suffix in (f"{csv_name}.csv", "documents.md", "guide.md")
    ]
    for output in paths:
        _require_new(output)
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(_header(adjudication))
    binding = _binding(source)
    for task in tasks:
        writer.writerow(
            (
                *_read_only(task, binding, reviews),
                *[""] * len(_field_names(adjudication)),
            )
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    for output, contents, encoding in zip(
        paths,
        (buffer.getvalue(), _documents(tasks), _guide(adjudication)),
        ("utf-8-sig", "utf-8", "utf-8"),
        strict=True,
    ):
        with output.open("x", encoding=encoding, newline="") as handle:
            handle.write(contents)
    return paths


def export_annotation_sheet(sheet: Path, out_dir: Path) -> list[Path]:
    source = _blank_sheet(sheet)
    return _export(source, _tasks(source["pairs"]), sheet, out_dir)


def export_adjudication_sheet(template_path: Path, out_dir: Path) -> list[Path]:
    template, tasks, reviews, _ = _template(template_path)
    return _export(template, tasks, template_path, out_dir, reviews)


def _require_new(output: Path) -> None:
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"output already exists: {output}")


def _attest(
    identity: str, completed_by_human: bool, independence_attested: bool
) -> str:
    if (
        not identity.strip()
        or completed_by_human is not True
        or independence_attested is not True
    ):
        raise ValueError(
            "explicit human identity and both attestation flags are required"
        )
    return identity.strip()


def _newlines(value: str) -> str:
    return value.replace("\r\n", "\n").replace("\r", "\n")


def _quote_spans(value: str, document: dict[str, Any]) -> list[dict[str, Any]]:
    if not value.strip():
        return []
    spans = []
    for quote in QUOTE_SEPARATOR.split(_newlines(value)):
        if not quote.strip():
            raise ValueError("引文分隔符前後都須有逐字引文")
        pattern = re.compile(rf"(?={re.escape(quote)})")
        matches = [
            (paragraph["paragraph_id"], match.start())
            for paragraph in document["paragraphs"]
            for match in pattern.finditer(paragraph["text"])
        ]
        if len(matches) != 1:
            raise ValueError(
                f"{document['document_id']} 引文 {quote!r} 出現 {len(matches)} 次，須恰好一次"
            )
        paragraph_id, start = matches[0]
        spans.append(
            {
                "document_id": paragraph_id[0],
                "paragraph_id": paragraph_id,
                "start_char": start,
                "end_char": start + len(quote),
                "quote": quote,
            }
        )
    return spans


def _entries(value: str) -> list[str]:
    return [] if value == "none" else [token.strip() for token in value.split(";")]


def _tokens(value: str, allowed: Any, field: str) -> list[str]:
    tokens = _entries(value)
    for token in tokens:
        if token not in allowed:
            raise ValueError(f"{FIELDS[field]} 有無效代碼 {token!r}")
    return tokens


def _conditions(value: str) -> list[dict[str, str]]:
    conditions = []
    for entry in _entries(value):
        key, _, detail = entry.partition("=")
        side, separator, kind = key.strip().partition(".")
        if not separator:
            kind, side = side, ""
        if (
            kind not in CONDITION_KINDS
            or (separator and side not in ("A", "C"))
            or not detail.strip()
        ):
            raise ValueError(f"{FIELDS['conditions']} 格式錯誤 {entry!r}")
        condition = {"kind": kind, "value": detail.strip()}
        if side:
            condition["side"] = side
        conditions.append(condition)
    return conditions


def _quantity_entry(value: str) -> dict[str, Any]:
    parts = value.split(maxsplit=1)
    if parts == ["unknown"]:
        return {"kind": "unknown"}
    if len(parts) == 2:
        kind, detail = parts
        if kind == "text":
            return {"kind": kind, "text": detail}
        if kind in ("exact", "min", "max", "range"):
            pattern = RANGE_QUANTITY if kind == "range" else NUMBER_QUANTITY
            match = pattern.fullmatch(" ".join(detail.split()))
            if match:
                return _numeric_quantity(kind, match.groupdict())
    raise ValueError(f"{FIELDS['quantity']} 格式錯誤 {value!r}")


def _numeric_quantity(kind: str, values: dict[str, Any]) -> dict[str, Any]:
    quantity: dict[str, Any] = {"kind": kind}
    if kind == "range":
        lower, upper = values["lower"], values["upper"]
        if Decimal(lower) > Decimal(upper):
            raise ValueError("range 下限須小於或等於上限")
        quantity.update(
            lower=lower,
            upper=upper,
            lower_inclusive=values["opening"] == "[",
            upper_inclusive=values["closing"] == "]",
        )
    else:
        quantity["value"] = values["value"]
    unit = values["unit"]
    if unit in ("days", "hours"):
        quantity["unit"] = unit
    elif unit:
        quantity.update(unit="money", currency=unit)
    if values["period"]:
        count = values["count"] or "1"
        if Decimal(count) <= 0:
            raise ValueError("數量週期須大於零")
        quantity["period"] = {"unit": values["period"].rstrip("s"), "count": count}
    return quantity


def _quantity(value: str) -> dict[str, Any]:
    lines = _newlines(value).split("\n")
    if len(lines) == 1 and not lines[0].startswith(("A:", "C:")):
        return _quantity_entry(lines[0])
    quantities: dict[str, list[dict[str, Any]]] = {}
    for line in lines:
        side, _, entry = line.strip().partition(":")
        if side not in ("A", "C"):
            raise ValueError("多筆數量每行須以 A: 或 C: 開頭")
        quantities.setdefault(side, []).append(_quantity_entry(entry.strip()))
    return quantities


def _affirm(value: str, field: str) -> None:
    if value.lower() != "yes":
        raise ValueError(f"{FIELDS[field]} 須由本人填寫 yes 才能匯入")


def _record(task: Task, cells: dict[str, str], adjudication: bool) -> dict[str, Any]:
    values = {key: value.strip() for key, value in cells.items()}
    blanks = [
        FIELDS[key]
        for key, value in values.items()
        if not value and key not in ("anchor_quote", "contract_quotes")
    ]
    if blanks:
        raise ValueError("必填欄位空白 " + "、".join(blanks))
    _affirm(values["read_every_paragraph"], "read_every_paragraph")
    if adjudication:
        _affirm(values["resolved"], "resolved")

    advertisement, contract = task.pair["documents"]
    ad_spans = _quote_spans(cells["anchor_quote"], advertisement)
    contract_spans = _quote_spans(cells["contract_quotes"], contract)
    return {
        "unit_id": task.unit_id,
        "topic": task.topic,
        "status": values["status"],
        "alignment_kind": values["alignment_kind"],
        "anchor_quote": ad_spans[0]["quote"] if ad_spans else None,
        "anchor_claim_id": None,
        "contract_claim_ids": [],
        "condition_key": values["condition_key"],
        "conditions": _conditions(values["conditions"]),
        "quantity": _quantity(values["quantity"]),
        "allowed_operations": _tokens(
            values["allowed_operations"], OPERATIONS, "allowed_operations"
        ),
        "importance": values["importance"],
        "reason_codes": _tokens(values["reason_codes"], DETAILS, "reason_codes"),
        "rationale": values["rationale"],
        "evidence_spans": ad_spans + contract_spans,
        "inspected_paragraph_ids": {
            side: [p["paragraph_id"] for p in document["paragraphs"]]
            for side, document in (("A", advertisement), ("C", contract))
        },
    }


def _import_records(
    csv_path: Path,
    source: dict[str, Any],
    tasks: list[Task],
    reviews: dict[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    adjudication = reviews is not None
    binding = _binding(source)
    fields = _field_names(adjudication)
    header = _header(adjudication)
    by_key = {(task.pair["pair_id"], task.unit_id): task for task in tasks}
    records = {}
    seen: set[tuple[str, str]] = set()
    errors = []
    try:
        with csv_path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, strict=True)
            if tuple(next(reader, [])) != header:
                raise ValueError("CSV 欄名與匯出格式不同，請保留全部欄名及順序")
            for number, row in enumerate(reader, start=2):
                if not row:
                    continue
                if len(row) != len(header):
                    errors.append(f"第 {number} 列：欄數錯誤")
                    continue
                key = (row[0], row[1])
                label = f"第 {number} 列（{row[0]}/{row[1]}）"
                task = by_key.get(key)
                if task is None or key in seen:
                    errors.append(f"{label}：未知或重複的題目")
                    continue
                seen.add(key)
                read_only = _read_only(task, binding, reviews)
                if (
                    tuple(_newlines(cell) for cell in row[: len(read_only)])
                    != read_only
                ):
                    errors.append(f"{label}：唯讀欄位或來源綁定不同")
                    continue
                try:
                    unit = _record(
                        task,
                        dict(zip(fields, row[len(read_only) :], strict=True)),
                        adjudication,
                    )
                except ValueError as exc:
                    errors.append(f"{label}：{exc}")
                    continue
                issues = validate_review_record(unit, task.pair)
                if issues:
                    errors.extend(f"{label}：{issue}" for issue in issues)
                else:
                    records[task.unit_id] = unit
    except csv.Error as exc:
        raise ValueError(f"無法讀取 CSV 第 {reader.line_num} 行：{exc}") from exc
    errors.extend(
        f"{pair_id}/{unit_id}：缺少題目"
        for pair_id, unit_id in by_key
        if (pair_id, unit_id) not in seen
    )
    if errors:
        raise ValueError("CSV 匯入失敗\n" + "\n".join(errors))
    return records


def import_annotation_sheet(
    sheet: Path,
    csv_path: Path,
    annotator_id: str,
    output: Path,
    *,
    completed_by_human: bool,
    independence_attested: bool,
) -> None:
    _require_new(output)
    identity = _attest(annotator_id, completed_by_human, independence_attested)
    source = _blank_sheet(sheet)
    units = _import_records(csv_path, source, _tasks(source["pairs"]))
    _write_new(
        output,
        {
            **{
                field: source[field]
                for field in (
                    "schema_version",
                    "sheet_role",
                    "split",
                    "dataset_sha256",
                    "freeze_sha256",
                )
            },
            "review_status": "completed_independent_sheet",
            "annotator_id": identity,
            "completed_by_human": completed_by_human,
            "independence_attested": independence_attested,
            "pairs": [
                {
                    **{
                        field: pair[field]
                        for field in ("pair_id", "family_id", "split")
                    },
                    "documents": [
                        {
                            key: doc[key]
                            for key in (
                                "document_id",
                                "role",
                                "language",
                                "text",
                                "paragraphs",
                            )
                            if key in doc
                        }
                        for doc in pair["documents"]
                    ],
                    "units": [units[unit["unit_id"]] for unit in pair["units"]],
                }
                for pair in source["pairs"]
            ],
        },
    )


def import_adjudication_sheet(
    template_path: Path,
    csv_path: Path,
    adjudicator_id: str,
    output: Path,
    *,
    completed_by_human: bool,
    independence_attested: bool,
) -> None:
    _require_new(output)
    identity = _attest(adjudicator_id, completed_by_human, independence_attested)
    template, tasks, reviews, annotators = _template(template_path)
    if identity in {annotator.strip() for annotator in annotators}:
        raise ValueError("裁決者須是獨立於兩位標註者的第三人")
    units = _import_records(csv_path, template, tasks, reviews)
    _write_new(
        output,
        {
            **{key: template[key] for key in HASH_KEYS},
            "adjudicator_id": identity,
            "completed_by_human": completed_by_human,
            "independence_attested": independence_attested,
            "units": [
                {
                    "unit_id": task.unit_id,
                    "resolved": True,
                    "resolution": units[task.unit_id],
                }
                for task in tasks
            ],
        },
    )
