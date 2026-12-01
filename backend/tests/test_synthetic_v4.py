from __future__ import annotations

import re
import unicodedata
from collections import Counter
from pathlib import Path

from app.example import example_request, example_scenarios
from eval.annotate_helper import prepare_blind_sheets
from eval.cli import main
from eval.dataset import (
    draft_pairs,
    freeze,
    load_json,
    validate_payload,
    verify_reproducible,
)
from eval.scoring import STATUSES
from eval.synthetic import generated_payload
from eval.synthetic_v4 import generated_v4


def test_v4_cli_generates_deterministic_bytes(tmp_path: Path) -> None:
    first, second = (tmp_path / filename for filename in ("first.json", "second.json"))
    for path in (first, second):
        assert main(["generate-draft", "--version", "v4", "--output", str(path)]) == 0
    assert first.read_bytes() == second.read_bytes()
    payload = load_json(first)
    assert payload["generator"] == "synthetic-pairs-v4"
    assert payload["schema_version"] == 2
    assert payload == generated_v4()
    assert validate_payload(payload) == []
    assert verify_reproducible(payload)


def test_v4_families_and_split_rosters() -> None:
    payload = generated_v4()
    pairs = payload["pairs"]
    dev_ids = {"R01", "R02"}
    candidate_ids = {f"R{index:02d}" for index in range(3, 11)}
    families = set()
    for pair in pairs:
        family = pair["family_id"]
        assert family.startswith("V4-")
        assert family == pair["source_family_id"]
        families.add(family)
        assert 3 <= len(pair["selected_topics"]) <= 5
        assert 3 <= len(pair["annotation_tasks"]) <= 5
        assert set(pair["selected_topics"]) == {
            task["topic"] for task in pair["annotation_tasks"]
        }
    assert len(pairs) == len(families) == 10
    for split, ids in (("dev", dev_ids), ("candidate_test", candidate_ids)):
        assert {pair["pair_id"] for pair in pairs if pair["split"] == split} == ids
        drafted = draft_pairs(payload, dev_ids | candidate_ids, split)
        assert {pair["pair_id"] for pair in drafted} == ids
        assert all(
            unit["status"] == unit["draft_status_hypothesis"]
            for pair in drafted
            for unit in pair["units"]
        )


def test_v4_evidence_slices_resolve_to_original_code_points() -> None:
    payload = generated_v4()
    sources = {
        (pair["pair_id"], doc["document_id"][-1]): doc["text"]
        for pair in payload["pairs"]
        for doc in pair["documents"]
    }
    tested_non_bmp_prefix = False
    for unit in payload["authoring_reference"]["units"]:
        spans = unit["evidence_spans"]
        ad_quotes = {span["quote"] for span in spans if span["document_id"] == "A"}
        sides = {span["document_id"] for span in spans}
        if unit["alignment_kind"] == "advertisement_anchor":
            assert unit["anchor_quote"] in ad_quotes
        elif unit["alignment_kind"] == "contract_only":
            assert sides == {"C"}
            assert unit["anchor_quote"] is None
        else:
            assert unit["alignment_kind"] == "both_absent"
            assert unit["reason_codes"] == ["BOTH_NOT_STATED"]
            assert spans == []
        assert bool(unit["contract_claim_ids"]) == ("C" in sides)
        for span in spans:
            side = span["document_id"]
            assert span["paragraph_id"].startswith(side)
            paragraphs = [
                line
                for line in sources[(unit["pair_id"], side)].splitlines()
                if line.strip()
            ]
            paragraph = paragraphs[int(span["paragraph_id"][1:]) - 1]
            start, end = span["start_char"], span["end_char"]
            assert 0 <= start < end <= len(paragraph)
            assert paragraph[start:end] == span["quote"]
            tested_non_bmp_prefix |= any(
                ord(char) > 0xFFFF for char in paragraph[:start]
            )
    assert tested_non_bmp_prefix


def test_v4_has_balanced_statuses_and_predefined_important_differences() -> None:
    payload = generated_v4()
    units = payload["authoring_reference"]["units"]
    counts = Counter(unit["draft_status_hypothesis"] for unit in units)
    assert 36 <= len(units) <= 44
    assert set(counts) == set(STATUSES)
    assert max(counts.values()) - min(counts.values()) <= 3
    important = [unit for unit in units if unit["importance"] == "important"]
    assert len(important) == 10
    assert {unit["draft_status_hypothesis"] for unit in important} == {
        "COMPARABLE_DIFFERENCE"
    }
    assert all(
        unit["conditions"]
        and unit["quantity"]
        and unit["allowed_operations"]
        and unit["rationale"]
        for unit in units
    )


def _sentences(text: str) -> set[str]:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    pieces = re.split(r"[。!?]+|\.(?=\s|$)|[\r\n]+", normalized)
    return {line for piece in pieces if (line := " ".join(piece.split()))}


def test_v4_shares_no_sentences_with_prior_sets_or_examples() -> None:
    def dataset_sentences(version: str) -> set[str]:
        return {
            sentence
            for pair in generated_payload(version=version)["pairs"]
            for doc in pair["documents"]
            for sentence in _sentences(doc["text"])
        }

    v4 = dataset_sentences("v4")
    examples = {
        sentence
        for request in [
            example_request(),
            *(case["request"] for case in example_scenarios()),
        ]
        for document in request.documents
        for sentence in _sentences(document.text)
    }
    for name, prior in [
        ("v2", dataset_sentences("v2")),
        ("v3", dataset_sentences("v3")),
        ("app examples", examples),
    ]:
        overlap_count = len(v4 & prior)
        assert overlap_count == 0, f"{name} shares {overlap_count} sentence(s) with v4"


def test_v4_blind_sheets_export_both_splits_with_blank_answers(tmp_path: Path) -> None:
    dataset_path = tmp_path / "v4.json"
    freeze_path = tmp_path / "v4.freeze.json"
    assert (
        main(["generate-draft", "--version", "v4", "--output", str(dataset_path)]) == 0
    )
    manifest = freeze(dataset_path, freeze_path)
    assert "backend/eval/synthetic_v4.py" in manifest["source_file_sha256"]
    assert manifest["scoring_authorized"] is False
    blanks = {
        "alignment_kind": None,
        "anchor_claim_id": None,
        "anchor_quote": None,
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
    for split in ("dev", "candidate_test"):
        expected_pairs = {
            pair["pair_id"]: pair
            for pair in load_json(dataset_path)["pairs"]
            if pair["split"] == split
        }
        paths = prepare_blind_sheets(dataset_path, freeze_path, tmp_path / split, split)
        assert len(paths) == 2
        for path in paths:
            sheet = load_json(path)
            assert sheet["split"] == split
            assert sheet["annotator_id"] is None
            assert sheet["completed_by_human"] is False
            assert "authoring_reference" not in sheet
            assert "draft_status_hypothesis" not in path.read_text(encoding="utf-8")
            assert {pair["pair_id"] for pair in sheet["pairs"]} == expected_pairs.keys()
            for pair in sheet["pairs"]:
                original = expected_pairs[pair["pair_id"]]
                assert pair["units"] == [
                    {**task, **blanks} for task in original["annotation_tasks"]
                ]
                assert [
                    {
                        field: value
                        for field, value in doc.items()
                        if field != "paragraphs"
                    }
                    for doc in pair["documents"]
                ] == original["documents"]
