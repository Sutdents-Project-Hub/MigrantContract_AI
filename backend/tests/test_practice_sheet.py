"""Synthetic CSV practice fixtures confined to pytest temporary directories."""

import csv
import json

import pytest

from eval.annotate_helper import prepare_blind_sheets
from eval.annotation_csv import FIELDS, METADATA
from eval.cli import main
from eval.dataset import canonical_hash, freeze, load_json, sha256_bytes
from eval.synthetic import generated_payload

CANDIDATE_MARKER = "CANDIDATE-SOURCE-AND-DRAFT-MUST-STAY-BLIND"


def _write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def sources(tmp_path):
    dataset = tmp_path / "synthetic-draft-v2.json"
    frozen = tmp_path / "dev.freeze.json"
    payload = generated_payload(version="v2")
    dev_ids = {p["pair_id"] for p in payload["pairs"] if p["split"] == "dev"}
    refs = {
        ref["unit_id"]: ref
        for ref in payload["authoring_reference"]["units"]
        if ref["pair_id"] in dev_ids
    }
    for pair in payload["pairs"]:
        if pair["split"] == "candidate_test":
            doc = pair["documents"][0]
            doc["text"] += f"\n\n{CANDIDATE_MARKER}"
            pair["document_sha256"][doc["document_id"]] = sha256_bytes(
                doc["text"].encode()
            )
    for ref in payload["authoring_reference"]["units"]:
        if ref["pair_id"] not in dev_ids:
            ref["condition_key"] = CANDIDATE_MARKER
    # Exercise comparable structured fields as well as v2's source-only defaults.
    salary, meals = refs["P01-U01"], refs["P01-U02"]
    salary["conditions"] = [{"kind": "full_month", "side": "A", "value": "yes"}]
    meals["conditions"] = []
    for ref, amount in ((salary, "34000"), (meals, "1500")):
        ref["quantity"] = {
            "kind": "exact",
            "value": amount,
            "unit": "money",
            "currency": "TWD",
            "period": {"unit": "month", "count": "1"},
        }
    span = salary["evidence_spans"][0]
    span["end_char"] = span["quote"].index("TWD")
    span["quote"] = span["quote"][: span["end_char"]]
    del payload["content_sha256"]
    payload["content_sha256"] = canonical_hash(payload)
    _write_json(dataset, payload)
    freeze(dataset, frozen)
    return dataset, frozen, refs


def _completed(blank, folder, refs, *, wrong=False):
    assert (
        main(
            ["export-annotation-sheet", "--sheet", str(blank), "--out-dir", str(folder)]
        )
        == 0
    )
    with (folder / f"{blank.stem}-tasks.csv").open(
        encoding="utf-8-sig", newline=""
    ) as handle:
        reader = csv.DictReader(handle)
        headers, rows = reader.fieldnames, list(reader)
    for row in rows:
        key = row[METADATA[1]]
        ref = refs.get(key)
        fields = dict(
            status="INSUFFICIENT_OR_UNCERTAIN",
            alignment_kind="both_absent",
            condition_key="unknown",
            conditions="none",
            quantity="unknown",
            allowed_operations="none",
            importance="ordinary",
            reason_codes="BOTH_NOT_STATED",
            rationale="Synthetic test entry.",
            read_every_paragraph="yes",
        )
        if ref:
            fields.update(
                status=ref["draft_status_hypothesis"],
                alignment_kind=ref["alignment_kind"],
                condition_key=ref["condition_key"],
                importance=ref["importance"],
                reason_codes="BOTH_NOT_STATED"
                if ref["alignment_kind"] == "both_absent"
                else "none",
            )
            for side, field in (("A", "anchor_quote"), ("C", "contract_quotes")):
                fields[field] = "\n||\n".join(
                    span["quote"]
                    for span in ref["evidence_spans"]
                    if span["document_id"] == side
                )
        if key == "P01-U01":
            fields.update(
                anchor_quote="Guaranteed gross base salary",
                conditions="A.full_month=yes",
                quantity="exact 34000.00 TWD per 1.0 months",
            )
            if wrong:
                fields["anchor_quote"] += "\n||\nTWD 34,000 per full month."
        if key == "P01-U02":
            fields["quantity"] = "exact 1500 TWD per month"
            if wrong:
                fields.update(
                    status="NOT_DIRECTLY_COMPARABLE",
                    condition_key=CANDIDATE_MARKER,
                    conditions="A.full_month=yes",
                    quantity="exact 1200 TWD per month",
                    importance="ordinary",
                )
        if key == "P01-U03" and wrong:
            fields.update(
                alignment_kind="contract_only",
                anchor_quote="",
                contract_quotes=refs["P01-U01"]["evidence_spans"][1]["quote"],
            )
        row.update({FIELDS[field]: value for field, value in fields.items()})
    filled, output = folder / "filled.csv", folder / "completed.json"
    with filled.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, headers)
        writer.writeheader()
        writer.writerows(rows)
    assert (
        main(
            [
                "import-annotation-sheet",
                "--sheet",
                str(blank),
                "--csv",
                str(filled),
                "--annotator-id",
                f"synthetic-{blank.stem}",
                "--completed-by-human",
                "--independence-attested",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    return output


@pytest.fixture
def completed_dev(tmp_path, sources):
    dataset, frozen, refs = sources
    a, b = prepare_blind_sheets(dataset, frozen, tmp_path / "dev", "dev")
    return (
        _completed(a, tmp_path / "dev-a", refs, wrong=True),
        _completed(b, tmp_path / "dev-b", refs),
    )


def _check(sources, sheet, report, *, other=None):
    dataset, frozen, _ = sources
    return main(
        [
            "check-practice-sheet",
            "--dataset",
            str(dataset),
            "--freeze",
            str(frozen),
            "--sheet",
            str(sheet),
            "--output",
            str(report),
            *(["--other", str(other)] if other is not None else []),
        ]
    )


def test_dev_csv_round_trip_shows_only_dev_feedback(tmp_path, sources, completed_dev):
    sheet, other = completed_dev
    report = tmp_path / "feedback.md"
    assert _check(sources, sheet, report, other=other) == 0
    text = report.read_text(encoding="utf-8")
    assert "作者草稿參考（非人核標準答案，可能有錯）" in text
    assert "| `status` | 18/19 | 1 | 0 |" in text
    assert "| `alignment_kind` | 18/19 | 1 | 0 |" in text
    assert "| `evidence_sides` | 18/19 | 1 | 0 |" in text
    assert "| `evidence_spans` | 16/18 | 2 | 1 |" in text
    assert "| `condition_key` | 18/19 | 1 | 0 |" in text
    assert "| `conditions` | 1/2 | 1 | 17 |" in text
    assert "| `quantity` | 1/2 | 1 | 17 |" in text
    assert "| `importance` | 18/19 | 1 | 0 |" in text
    assert "相符。A04 [0, 28)" in text
    assert "有差異。A04 [30, 56)" in text  # Adjacent to the reference, no overlap.
    assert "A04 [0, 30) ` Guaranteed gross base salary:  `" in text
    assert "〈五態（互斥）〉第 3 步" in text
    assert "`status` 一致 18/19。" in text
    assert (
        "| ` P01-U02 ` | ` NOT_DIRECTLY_COMPARABLE ` | ` COMPARABLE_DIFFERENCE ` |"
        in text
    )
    assert (
        "| ` P01-U01 ` | ` CONSISTENT ` | ` CONSISTENT ` | ` evidence_spans ` |" in text
    )
    assert CANDIDATE_MARKER not in text
    assert all(
        task["unit_id"] not in text
        for pair in load_json(sources[0])["pairs"]
        if pair["split"] == "candidate_test"
        for task in pair["annotation_tasks"]
    )


def test_practice_refuses_candidate_in_either_input(
    tmp_path, sources, completed_dev, capsys
):
    dataset, frozen, _ = sources
    candidate, _ = prepare_blind_sheets(dataset, frozen, tmp_path / "candidate")
    candidate = _completed(candidate, tmp_path / "candidate-a", {})
    report = tmp_path / "feedback.md"
    assert _check(sources, candidate, report) == 2
    assert _check(sources, completed_dev[0], report, other=candidate) == 2
    rejected = capsys.readouterr().err
    assert rejected.count("expected dev") == 2
    assert CANDIDATE_MARKER not in rejected
    assert not report.exists()


@pytest.mark.parametrize(
    ("alter", "message"),
    [
        ("dataset_sha256", "dataset/freeze hashes differ"),
        ("freeze_sha256", "dataset/freeze hashes differ"),
        ("split", "pair split differs"),
        ("pair_id", "pair roster differs"),
        ("text", "original source documents were altered"),
        ("units", "complete, unique task roster required"),
    ],
)
def test_practice_refuses_rebound_inputs(
    tmp_path, sources, completed_dev, capsys, alter, message
):
    sheet = load_json(completed_dev[0])
    pair = sheet["pairs"][0]
    if alter.endswith("_sha256"):
        sheet[alter] = "0" * 64
    elif alter == "split":
        pair["split"] = "candidate_test"
    elif alter == "pair_id":
        pair["pair_id"] = next(
            p["pair_id"]
            for p in load_json(sources[0])["pairs"]
            if p["split"] == "candidate_test"
        )
    elif alter == "text":
        pair["documents"][0]["text"] += "\n" + CANDIDATE_MARKER
    else:
        pair["units"].pop()
    tampered, report = tmp_path / "tampered.json", tmp_path / "feedback.md"
    _write_json(tampered, sheet)
    assert _check(sources, tampered, report) == 2
    assert message in capsys.readouterr().err
    assert not report.exists()


def test_practice_report_refuses_overwrite(tmp_path, sources, completed_dev, capsys):
    sheet, _ = completed_dev
    report = tmp_path / "feedback.md"
    assert _check(sources, sheet, report) == 0
    before = report.read_bytes()
    assert _check(sources, sheet, report) == 2
    assert "回饋報告已存在" in capsys.readouterr().err
    assert report.read_bytes() == before
    assert "兩位標註者" not in before.decode()
