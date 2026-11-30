"""Temporary synthetic tool fixtures. They are never human research records."""

import csv
import json

import pytest

from eval.annotate_helper import (
    _read_sheet,
    _roster,
    merge_annotations,
    prepare_blind_sheets,
)
from eval.annotation_csv import FIELDS, METADATA, REVIEW_COLUMNS
from eval.cli import main
from eval.dataset import canonical_hash, freeze, load_json, sha256_bytes, verify_freeze
from eval.scoring import validate_gold
from eval.synthetic import generated_payload

AD_ANCHOR = 'Synthetic pay, "before tax"'
AD_PARAGRAPH = f"🔧  {AD_ANCHOR} is stated."
AD_CONTEXT = "Addendum applies for full months."
CONTRACT_QUOTE = "整月稅前 33,000 元"
CONTRACT_CONTEXT = "本句僅供合成測試。"
AMBIGUOUS_QUOTE = "aba"
ATTESTATIONS = ["--completed-by-human", "--independence-attested"]


def _write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def sources(tmp_path):
    dataset, frozen = tmp_path / "synthetic.json", tmp_path / "synthetic.freeze.json"
    payload = generated_payload(version="v2")
    pair = next(p for p in payload["pairs"] if p["split"] == "candidate_test")
    for doc, extra in zip(
        pair["documents"],
        (
            [AD_PARAGRAPH, AD_CONTEXT, "ababa", "Repeated outside: ababa"],
            [f"𠮷：{CONTRACT_QUOTE}。", CONTRACT_CONTEXT],
        ),
        strict=True,
    ):
        doc["text"] += "\r\n\r\n" + "\r\n".join(extra)
        pair["document_sha256"][doc["document_id"]] = sha256_bytes(doc["text"].encode())
    payload.pop("content_sha256")
    payload["content_sha256"] = canonical_hash(payload)
    _write_json(dataset, payload)
    freeze(dataset, frozen)
    a, b = prepare_blind_sheets(dataset, frozen, tmp_path / "blind")
    return dataset, frozen, a, b


def _read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames, list(reader)


def _write_csv(path, headers, rows, *, encoding="utf-8-sig"):
    with path.open("w", encoding=encoding, newline="") as handle:
        writer = csv.DictWriter(handle, headers)
        writer.writeheader()
        writer.writerows(rows)


def _put(row, **fields):
    row.update({FIELDS[key]: value for key, value in fields.items()})


def _fake_entries(headers, rows, actor):
    for row in rows:
        _put(
            row,
            status="INSUFFICIENT_OR_UNCERTAIN",
            alignment_kind="both_absent",
            condition_key="unknown",
            conditions="none",
            quantity="unknown",
            allowed_operations="none",
            importance="ordinary",
            reason_codes="BOTH_NOT_STATED",
            rationale=f"{actor} 合成測試資料, fixture only\r\n第二行",
            read_every_paragraph="yes",
        )
        if FIELDS["resolved"] in headers:
            _put(row, resolved="yes")
    _put(
        rows[0],
        status="NOT_DIRECTLY_COMPARABLE"
        if actor == "test-only-b"
        else "COMPARABLE_DIFFERENCE",
        alignment_kind="advertisement_anchor",
        anchor_quote=f"{AD_ANCHOR}\r\n||\r\n{AD_CONTEXT}",
        contract_quotes=f"{CONTRACT_QUOTE}\r\n||\r\n{CONTRACT_CONTEXT}",
        condition_key="full month",
        conditions="A.full_month=yes; C.full_month=yes",
        quantity="A: range [34000, 36000) TWD per month\r\nC: exact 33000 TWD per month",
        allowed_operations="none",
        importance="important",
        reason_codes="PAY_BASIS_MISMATCH"
        if actor == "test-only-b"
        else "QUANTITY_DIFF",
    )
    _put(
        rows[1],
        status="ONE_SIDED",
        alignment_kind="contract_only",
        contract_quotes=CONTRACT_CONTEXT,
        condition_key="none",
        quantity="min 2 days per 7 days",
        reason_codes="ONLY_CONTRACT",
    )
    return rows


def _export_annotation(blank, folder):
    assert (
        main(
            ["export-annotation-sheet", "--sheet", str(blank), "--out-dir", str(folder)]
        )
        == 0
    )
    return folder / f"{blank.stem}-tasks.csv"


def _import_annotation_args(blank, filled, output, identity="test-only-a"):
    return [
        "import-annotation-sheet",
        "--sheet",
        str(blank),
        "--csv",
        str(filled),
        "--annotator-id",
        identity,
        *ATTESTATIONS,
        "--output",
        str(output),
    ]


def _complete_annotation(blank, folder, identity):
    exported = _export_annotation(blank, folder)
    headers, rows = _read_csv(exported)
    filled = folder / "filled.csv"
    _write_csv(filled, headers, _fake_entries(headers, rows, identity))
    output = folder / "completed.json"
    assert main(_import_annotation_args(blank, filled, output, identity)) == 0
    return output


def test_annotation_round_trip_bom_excel_crlf_and_unicode_offsets(tmp_path, sources):
    dataset, frozen, blank, _ = sources
    exported = _export_annotation(blank, tmp_path / "exchange")
    assert exported.read_bytes().startswith(b"\xef\xbb\xbf")
    assert b"\r\n" in exported.read_bytes()
    headers, rows = _read_csv(exported)
    assert headers[: len(METADATA)] == list(METADATA)
    assert len(rows) == 33
    assert all(
        row["topic_en / 主題英文"] and row["topic_zh / 主題中文"] for row in rows
    )
    assert all(not row[header] for row in rows for header in headers[len(METADATA) :])

    filled, output = tmp_path / "filled.csv", tmp_path / "completed.json"
    filled_rows = _fake_entries(headers, rows, "test-only-a")
    _write_csv(filled, headers, list(reversed(filled_rows)))
    assert main(_import_annotation_args(blank, filled, output)) == 0
    roster = _roster(load_json(dataset), "candidate_test")
    sheet, records = _read_sheet(output, "A", dataset, frozen, roster, "candidate_test")
    original = load_json(blank)
    assert len(records) == 33
    for field in ("dataset_sha256", "freeze_sha256", "sheet_role", "split"):
        assert sheet[field] == original[field]
    for pair, original_pair in zip(sheet["pairs"], original["pairs"], strict=True):
        assert pair["documents"] == original_pair["documents"]
        assert [u["unit_id"] for u in pair["units"]] == [
            u["unit_id"] for u in original_pair["units"]
        ]
    record = records[rows[0][METADATA[1]]]
    ad_span, ad_extra, contract_span, contract_extra = record["evidence_spans"]
    assert (ad_span["start_char"], ad_span["end_char"]) == (3, 3 + len(AD_ANCHOR))
    assert (contract_span["start_char"], contract_span["end_char"]) == (
        2,
        2 + len(CONTRACT_QUOTE),
    )
    assert [ad_extra["quote"], contract_extra["quote"]] == [
        AD_CONTEXT,
        CONTRACT_CONTEXT,
    ]
    assert record["anchor_quote"] == AD_ANCHOR
    assert record["conditions"] == [
        {"kind": "full_month", "side": "A", "value": "yes"},
        {"kind": "full_month", "side": "C", "value": "yes"},
    ]
    assert record["quantity"]["A"] == [
        {
            "kind": "range",
            "lower": "34000",
            "upper": "36000",
            "lower_inclusive": True,
            "upper_inclusive": False,
            "currency": "TWD",
            "unit": "money",
            "period": {"unit": "month", "count": "1"},
        }
    ]
    assert record["quantity"]["C"][0]["value"] == "33000"
    contract_only = records[rows[1][METADATA[1]]]
    assert contract_only["anchor_quote"] is None
    assert contract_only["quantity"]["period"] == {"unit": "day", "count": "7"}
    assert records[rows[2][METADATA[1]]]["evidence_spans"] == []


def test_blind_export_whitelists_sources_and_never_exports_draft_answers(
    tmp_path, sources
):
    _, _, blank, _ = sources
    source = load_json(blank)
    source["authoring_reference"] = {"draft_status_hypothesis": "PRIVATE-DRAFT-ANSWER"}
    source["pairs"][0]["units"][0]["model_output"] = "PRIVATE-MODEL-ANSWER"
    source["pairs"][0]["documents"][0]["metadata"] = "PRIVATE-DOCUMENT-METADATA"
    _write_json(blank, source)
    exported = _export_annotation(blank, tmp_path / "exchange")
    texts = [p.read_text(encoding="utf-8-sig") for p in exported.parent.iterdir()]
    for content in texts:
        for forbidden in ("authoring_reference", "draft_status_hypothesis", "PRIVATE-"):
            assert forbidden not in content
    document_text = (exported.parent / "annotator-A-documents.md").read_text()
    for pair in source["pairs"]:
        for doc in pair["documents"]:
            for paragraph in doc["paragraphs"]:
                assert f"**{paragraph['paragraph_id']}**\n" in document_text
                assert f"\n{paragraph['text']}\n" in document_text


def test_bad_rows_report_missing_ambiguous_blank_and_unread(tmp_path, sources, capsys):
    _, _, blank, _ = sources
    exported = _export_annotation(blank, tmp_path / "exchange")
    headers, rows = _read_csv(exported)
    _fake_entries(headers, rows, "test-only-a")
    _put(rows[0], anchor_quote="never present")
    _put(rows[1], anchor_quote=AMBIGUOUS_QUOTE)
    _put(rows[2], condition_key="", quantity="")
    _put(rows[3], read_every_paragraph="no")
    _put(rows[4], status="CONSISTENT")
    filled, output = tmp_path / "filled.csv", tmp_path / "new.json"
    _write_csv(filled, headers, rows)
    assert main(_import_annotation_args(blank, filled, output)) == 2
    errors = capsys.readouterr().err
    assert "第 2 列" in errors and "'never present' 出現 0 次" in errors
    assert "第 3 列" in errors and "'aba' 出現 4 次" in errors
    assert "第 4 列" in errors and "必填欄位空白" in errors
    assert FIELDS["condition_key"] in errors and FIELDS["quantity"] in errors
    assert "第 5 列" in errors and FIELDS["read_every_paragraph"] in errors
    assert "第 6 列" in errors and "bilateral judgments require evidence" in errors
    assert "Traceback" not in errors
    assert not output.exists()


@pytest.mark.parametrize("flag", ATTESTATIONS)
@pytest.mark.parametrize(
    ("stage", "identity"),
    [("annotation", "annotator"), ("adjudication", "adjudicator")],
)
def test_cli_requires_each_explicit_attestation(stage, identity, flag, capsys):
    source = "--sheet" if stage == "annotation" else "--template"
    with pytest.raises(SystemExit) as failure:
        main(
            [
                f"import-{stage}-sheet",
                source,
                "unused.json",
                "--csv",
                "unused.csv",
                f"--{identity}-id",
                "test-only",
                "--output",
                "unused-output.json",
                *(token for token in ATTESTATIONS if token != flag),
            ]
        )
    assert failure.value.code == 2
    assert f"required: {flag}" in capsys.readouterr().err


def test_annotation_refuses_overwrite_before_writing_any_other_file(
    tmp_path, sources, capsys
):
    _, _, blank, _ = sources
    occupied = tmp_path / "annotator-A-guide.md"
    occupied.write_bytes(b"keep")
    assert (
        main(
            [
                "export-annotation-sheet",
                "--sheet",
                str(blank),
                "--out-dir",
                str(tmp_path),
            ]
        )
        == 2
    )
    assert not (tmp_path / "annotator-A-tasks.csv").exists()
    assert not (tmp_path / "annotator-A-documents.md").exists()
    assert main(_import_annotation_args(blank, tmp_path / "missing.csv", occupied)) == 2
    assert occupied.read_bytes() == b"keep"
    assert capsys.readouterr().err.count("output already exists") == 2


def test_annotation_rejects_wrong_role_and_changed_csv_roster(
    tmp_path, sources, capsys
):
    _, _, a, b = sources
    headers, rows = _read_csv(_export_annotation(a, tmp_path / "exchange"))
    filled, output = tmp_path / "filled.csv", tmp_path / "output.json"
    _write_csv(
        filled, headers, _fake_entries(headers, rows, "test-only-a"), encoding="utf-8"
    )
    assert main(_import_annotation_args(b, filled, output)) == 2
    assert "來源綁定不同" in capsys.readouterr().err
    _write_csv(filled, headers, [rows[0], *rows[:-1]], encoding="utf-8")
    assert main(_import_annotation_args(a, filled, output)) == 2
    errors = capsys.readouterr().err
    assert (
        "未知或重複的題目" in errors and f"{rows[-1][METADATA[1]]}：缺少題目" in errors
    )
    assert not output.exists()


def test_adjudication_round_trip_explicit_all_units_and_existing_gold_gate(
    tmp_path,
    sources,
    capsys,
):
    dataset, frozen, a, b = sources
    completed_a = _complete_annotation(a, tmp_path / "a", "test-only-a")
    completed_b = _complete_annotation(b, tmp_path / "b", "test-only-b")
    report_path = tmp_path / "agreement.json"
    report = merge_annotations(dataset, frozen, completed_a, completed_b, report_path)
    assert report["status_agreement"]["numerator"] == 32
    template = report["adjudication_template"]
    assert all(
        row["resolution"] is None and row["resolved"] is False
        for row in template["units"]
    )
    first = template["units"][0]["unit_id"]
    template["spreadsheet_context"]["reviews"][first]["A"]["quantity"][
        "model_output"
    ] = "PRIVATE-MODEL-ANSWER"
    template["authoring_reference"] = {
        "draft_status_hypothesis": "PRIVATE-DRAFT-ANSWER"
    }
    report["disagreements"][0]["unrelated_model_output"] = (
        "PRIVATE-DISAGREEMENT-METADATA"
    )
    _write_json(report_path, report)

    out_dir = tmp_path / "judge"
    export_args = [
        "export-adjudication-sheet",
        "--template",
        str(report_path),
        "--out-dir",
        str(out_dir),
    ]
    assert main(export_args) == 0
    assert main(export_args) == 2
    assert "output already exists" in capsys.readouterr().err
    for path in out_dir.iterdir():
        assert "PRIVATE-" not in path.read_text(encoding="utf-8-sig")
    headers, rows = _read_csv(out_dir / "agreement-adjudication.csv")
    assert headers[len(METADATA) : len(METADATA) + len(REVIEW_COLUMNS)] == list(
        REVIEW_COLUMNS
    )
    assert "COMPARABLE_DIFFERENCE" in rows[0][REVIEW_COLUMNS[0]]
    assert "NOT_DIRECTLY_COMPARABLE" in rows[0][REVIEW_COLUMNS[1]]
    assert "test-only-a 合成測試資料" in rows[-1][REVIEW_COLUMNS[0]]
    assert "test-only-b 合成測試資料" in rows[-1][REVIEW_COLUMNS[1]]
    assert all(
        not row[FIELDS["resolved"]] and not row[FIELDS["rationale"]] for row in rows
    )

    bare_path = tmp_path / "template.json"
    _write_json(bare_path, template)
    filled, output = tmp_path / "resolved.csv", tmp_path / "completed-judge.json"
    import_args = [
        "import-adjudication-sheet",
        "--template",
        str(bare_path),
        "--csv",
        str(filled),
        "--adjudicator-id",
        "test-only-judge",
        *ATTESTATIONS,
        "--output",
        str(output),
    ]
    _fake_entries(headers, rows, "test-only-judge")
    _put(rows[-1], resolved="no")
    _write_csv(filled, headers, rows)
    assert main(import_args) == 2
    assert f"{rows[-1][METADATA[1]]}）" in capsys.readouterr().err
    assert not output.exists()
    _put(rows[-1], resolved="yes")
    _write_csv(filled, headers, rows, encoding="utf-8")
    assert (
        main(
            [
                "test-only-a" if token == "test-only-judge" else token
                for token in import_args
            ]
        )
        == 2
    )
    assert "第三人" in capsys.readouterr().err
    assert main(import_args) == 0
    original_bytes = output.read_bytes()
    assert main(import_args) == 2
    assert output.read_bytes() == original_bytes
    assert "output already exists" in capsys.readouterr().err

    gold, sealed = (
        tmp_path / "test-only-gold.json",
        tmp_path / "test-only-gold.freeze.json",
    )
    merge_annotations(
        dataset,
        frozen,
        completed_a,
        completed_b,
        tmp_path / "agreement-final.json",
        adjudication_path=output,
        gold_path=gold,
        gold_freeze_path=sealed,
    )
    record = load_json(gold)
    assert validate_gold(record, dataset, gold, sealed) == []
    assert verify_freeze(dataset, sealed)[0]
    assert sum(len(pair["units"]) for pair in record["pairs"]) == 33
    assert all(
        unit["rationale"].startswith("test-only-judge")
        for pair in record["pairs"]
        for unit in pair["units"]
    )
