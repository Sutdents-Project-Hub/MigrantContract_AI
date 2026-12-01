import re
import unicodedata
from collections import Counter

import pytest

from app.example import example_scenarios
from eval.annotate_helper import prepare_blind_sheets
from eval.cli import main
from eval.dataset import (
    draft_pairs,
    freeze,
    load_json,
    validate_payload,
    verify_reproducible,
)
from eval.scoring import STATUSES, validate_review_record
from eval.synthetic import generate, generated_payload


@pytest.fixture(scope="module")
def payload():
    return generated_payload(version="v3")


def test_v3_cli_writes_deterministic_bytes(tmp_path, capsys):
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    assert main(["generate-draft", "--version", "v3", "--output", str(first)]) == 0
    generation_summary = capsys.readouterr().out
    assert '"dev": 2' in generation_summary
    assert '"candidate_test": 8' in generation_summary
    generate(second, version="v3")
    assert first.read_bytes() == second.read_bytes()
    assert (
        main(["validate-data", "--dataset", str(first), "--verify-reproducible"]) == 0
    )
    assert '"reproducible": true' in capsys.readouterr().out
    with pytest.raises(ValueError, match="only seed"):
        generated_payload(seed=1, version="v3")


def test_v3_split_and_families(payload):
    pairs = payload["pairs"]
    assert payload["schema_version"] == 2
    assert payload["generator"] == "synthetic-pairs-v3"
    assert payload["authoring_reference"]["review_status"] == "synthetic_draft_not_gold"
    assert payload["authoring_reference"]["not_for_annotators"] is True
    assert validate_payload(payload) == []
    assert verify_reproducible(payload)
    assert [pair["pair_id"] for pair in pairs] == [f"Q{i:02d}" for i in range(1, 11)]
    assert [pair["split"] for pair in pairs] == ["dev"] * 2 + ["candidate_test"] * 8
    families = {pair["family_id"] for pair in pairs}
    assert len(families) == 10
    assert all(family.startswith("V3-") for family in families)
    assert all(pair["source_family_id"] == pair["family_id"] for pair in pairs)
    assert all(3 <= len(set(pair["selected_topics"])) <= 5 for pair in pairs)
    assert all(
        {task["topic"] for task in pair["annotation_tasks"]}
        == set(pair["selected_topics"])
        for pair in pairs
    )
    assert (
        len({digest for pair in pairs for digest in pair["document_sha256"].values()})
        == 20
    )


@pytest.mark.parametrize(("split", "count"), [("dev", 8), ("candidate_test", 32)])
def test_v3_draft_pairs_use_only_requested_split(payload, split, count):
    pair_ids = {pair["pair_id"] for pair in payload["pairs"]}
    references = draft_pairs(payload, pair_ids, split=split)
    assert {pair["pair_id"] for pair in references} == {
        pair["pair_id"] for pair in payload["pairs"] if pair["split"] == split
    }
    assert sum(len(pair["units"]) for pair in references) == count
    assert all(
        unit["status"] == unit["draft_status_hypothesis"]
        for pair in references
        for unit in pair["units"]
    )


def test_v3_each_quote_matches_code_point_offsets_and_review_schema(payload):
    pairs = {pair["pair_id"]: pair for pair in payload["pairs"]}
    nonzero_offsets = 0
    for unit in payload["authoring_reference"]["units"]:
        pair = pairs[unit["pair_id"]]
        paragraphs = {
            f"{side}{index:02d}": line
            for doc in pair["documents"]
            for side in [doc["document_id"][-1]]
            for index, line in enumerate(
                (line for line in doc["text"].splitlines() if line.strip()), 1
            )
        }
        for span in unit["evidence_spans"]:
            start, end = span["start_char"], span["end_char"]
            paragraph = paragraphs[span["paragraph_id"]]
            assert span["paragraph_id"].startswith(span["document_id"])
            assert 0 <= start < end <= len(paragraph)
            assert paragraph[start:end] == span["quote"]
            nonzero_offsets += start > 0
        record = {
            **unit,
            "status": unit["draft_status_hypothesis"],
            "inspected_paragraph_ids": {
                side: [pid for pid in paragraphs if pid.startswith(side)]
                for side in ("A", "C")
            },
        }
        assert validate_review_record(record, pair) == [], unit["unit_id"]
    assert nonzero_offsets > 0


def test_v3_reference_distribution(payload):
    units = payload["authoring_reference"]["units"]
    assert 36 <= len(units) <= 44
    counts = Counter(unit["draft_status_hypothesis"] for unit in units)
    assert set(counts) == set(STATUSES)
    assert max(counts.values()) - min(counts.values()) <= 3
    important = [unit for unit in units if unit["importance"] == "important"]
    assert len(important) == 10
    assert all(
        unit["draft_status_hypothesis"] == "COMPARABLE_DIFFERENCE" for unit in important
    )


def _sentences(documents):
    result = set()
    for document in documents:
        normalized = unicodedata.normalize("NFKC", document).casefold()
        for sentence in re.split(r"[\r\n!?。]+|(?<!\d)\.|\.(?!\d)", normalized):
            sentence = " ".join(sentence.split())
            if sentence:
                result.add(sentence)
    return result


def test_v3_shares_no_sentence_with_v2_or_demo(payload):
    def texts(dataset):
        return (doc["text"] for pair in dataset["pairs"] for doc in pair["documents"])

    fresh = _sentences(texts(payload))
    historical = _sentences(texts(generated_payload(version="v2")))
    demo = _sentences(
        doc.text
        for scenario in example_scenarios()
        for doc in scenario["request"].documents
    )
    assert fresh and historical and demo
    shared_count = len(fresh & (historical | demo))
    assert shared_count == 0


@pytest.mark.parametrize(("split", "count"), [("dev", 8), ("candidate_test", 32)])
def test_v3_blind_sheets_keep_reference_private(tmp_path, split, count):
    dataset_path = tmp_path / "data.json"
    payload = generate(dataset_path, version="v3")
    freeze_path = tmp_path / "freeze.json"
    manifest = freeze(dataset_path, freeze_path)
    assert "backend/eval/synthetic_v3.py" in manifest["source_file_sha256"]
    assert manifest["scoring_authorized"] is False

    source_pairs = {p["pair_id"]: p for p in payload["pairs"] if p["split"] == split}
    sheets = prepare_blind_sheets(dataset_path, freeze_path, tmp_path / "sheets", split)
    assert len(sheets) == 2
    for path in sheets:
        sheet = load_json(path)
        assert sheet["annotator_id"] is None and not sheet["completed_by_human"]
        assert "authoring_reference" not in sheet
        assert {p["pair_id"] for p in sheet["pairs"]} == set(source_pairs)
        assert sum(len(pair["units"]) for pair in sheet["pairs"]) == count
        for pair in sheet["pairs"]:
            source = source_pairs[pair["pair_id"]]
            assert [doc["text"] for doc in pair["documents"]] == [
                doc["text"] for doc in source["documents"]
            ]
            assert len(pair["units"]) == len(source["annotation_tasks"])
            for task, unit in zip(
                source["annotation_tasks"], pair["units"], strict=True
            ):
                assert unit == {
                    **task,
                    "alignment_kind": None,
                    "anchor_quote": None,
                    "anchor_claim_id": None,
                    "contract_claim_ids": [],
                    "condition_key": None,
                    "conditions": None,
                    "quantity": None,
                    "allowed_operations": None,
                    "status": None,
                    "reason_codes": [],
                    "evidence_spans": [],
                    "importance": None,
                    "rationale": None,
                    "inspected_paragraph_ids": {"A": [], "C": []},
                }
