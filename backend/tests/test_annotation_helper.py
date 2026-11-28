"""Synthetic tool-validation fixtures only; these are never human research records."""

import copy
import json

import pytest

from eval.annotate_helper import merge_annotations, prepare_blind_sheets
from eval.dataset import (
    draft_pairs,
    freeze,
    load_json,
    validate_payload,
    verify_freeze,
    verify_reproducible,
)
from eval.scoring import score, validate_gold, validate_review_record
from eval.synthetic import generate, generated_payload


def _write(path, payload):
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def _setup(tmp_path):
    dataset = tmp_path / "v2.json"
    frozen = tmp_path / "v2.freeze.json"
    generate(dataset, version="v2")
    freeze(dataset, frozen)
    a, b = prepare_blind_sheets(dataset, frozen, tmp_path / "blind")
    return dataset, frozen, a, b


def _fill_test_fixture(dataset, path, identity):
    # Explicit fake attestations live only in pytest temp directories to exercise
    # format guards, not to claim any real person has reviewed this dataset.
    sheet = load_json(path)
    refs = {u["unit_id"]: u for u in load_json(dataset)["authoring_reference"]["units"]}
    sheet.update(
        annotator_id=identity, completed_by_human=True, independence_attested=True
    )
    for pair in sheet["pairs"]:
        for unit in pair["units"]:
            ref = copy.deepcopy(refs[unit["unit_id"]])
            unit.update(
                {
                    k: ref[k]
                    for k in (
                        "alignment_kind",
                        "anchor_quote",
                        "anchor_claim_id",
                        "contract_claim_ids",
                        "condition_key",
                        "conditions",
                        "quantity",
                        "evidence_spans",
                        "importance",
                        "reason_codes",
                    )
                }
            )
            unit.update(
                status=ref["draft_status_hypothesis"],
                allowed_operations=[],
                rationale="Synthetic validation fixture; not a human annotation.",
            )
            unit["inspected_paragraph_ids"] = {
                side: [
                    p["paragraph_id"]
                    for document in pair["documents"]
                    if (document["role"] == "advertisement") == (side == "A")
                    for p in document["paragraphs"]
                ]
                for side in ("A", "C")
            }
    _write(path, sheet)
    return sheet


def test_v1_bytes_and_contract_only_alignment_are_preserved():
    import hashlib

    v1 = generated_payload()
    assert (
        hashlib.sha256(
            json.dumps(v1, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        == "8556fc449e47576de5b0f1746835783e2787ad38e1a29884fc43d9163b9251b2"
    )
    reference = draft_pairs(v1, {"P03"})
    unit = reference[0]["units"][0]
    assert unit["alignment_kind"] == "contract_only"
    assert unit["anchor_quote"] is None
    prediction = copy.deepcopy(reference)
    prediction[0]["units"][0]["unit_id"] = "different-extractor-id"
    assert score(reference, prediction)["metrics"]["accuracy"]["value"] == 1
    wrong = copy.deepcopy(prediction)
    wrong[0]["units"][0]["status"] = "CONSISTENT"
    assert score(reference, wrong)["metrics"]["accuracy"]["value"] == 0
    assert reference[0]["units"][0]["evidence_spans"][0]["document_id"] == "C"


def test_v2_roster_reproducible_distinct_and_balanced(tmp_path):
    payload = generated_payload(version="v2")
    assert validate_payload(payload) == []
    assert verify_reproducible(payload)
    assert len(payload["authoring_reference"]["units"]) == 52
    assert len(draft_pairs(payload, {"P01", "P02", "P03", "P04"})) == 4
    assert len({p["family_id"] for p in payload["pairs"]}) == 12
    assert len({d["text"] for p in payload["pairs"] for d in p["documents"]}) == 24
    units = payload["authoring_reference"]["units"]
    assert all(
        8 <= sum(u["draft_status_hypothesis"] == status for u in units) <= 12
        for status in {u["draft_status_hypothesis"] for u in units}
    )
    assert sum(u["importance"] == "important" for u in units) == 10
    out = tmp_path / "v2.json"
    generate(out, version="v2")
    before = out.read_bytes()
    with pytest.raises(FileExistsError):
        generate(out, version="v2")
    assert out.read_bytes() == before


def test_blind_sheets_export_only_sources_and_empty_fields(tmp_path):
    dataset, frozen, a, b = _setup(tmp_path)
    for path in (a, b):
        sheet = load_json(path)
        raw = path.read_text()
        assert "authoring_reference" not in raw
        assert "draft_status_hypothesis" not in raw
        assert "COMPARABLE_DIFFERENCE" not in raw
        assert sheet["annotator_id"] is None
        assert all(
            u["status"] is None
            and u["alignment_kind"] is None
            and u["conditions"] is None
            and u["importance"] is None
            and u["evidence_spans"] == []
            for p in sheet["pairs"]
            for u in p["units"]
        )
        for pair in sheet["pairs"]:
            for document in pair["documents"]:
                for paragraph in document["paragraphs"]:
                    assert (
                        document["text"][
                            paragraph["document_start_char"] : paragraph[
                                "document_end_char"
                            ]
                        ]
                        == paragraph["text"]
                    )
    with pytest.raises(FileExistsError):
        prepare_blind_sheets(dataset, frozen, a.parent)
    with pytest.raises(ValueError, match="identity"):
        merge_annotations(dataset, frozen, a, b, tmp_path / "agreement.json")
    assert not (tmp_path / "agreement.json").exists()


def test_agreement_does_not_emit_gold_or_auto_adjudicate(tmp_path):
    dataset, frozen, a, b = _setup(tmp_path)
    _fill_test_fixture(dataset, a, "test-only-a")
    sheet_b = _fill_test_fixture(dataset, b, "test-only-b")
    sheet_b["pairs"][0]["units"][1]["status"] = "INSUFFICIENT_OR_UNCERTAIN"
    _write(b, sheet_b)
    agreement = merge_annotations(dataset, frozen, a, b, tmp_path / "agreement.json")
    assert agreement["status_agreement"] == {
        "numerator": 32,
        "denominator": 33,
        "value": 32 / 33,
    }
    assert agreement["cohen_kappa"] is not None
    assert len(agreement["disagreements"]) == 1
    assert all(
        row["resolved"] is False and row["resolution"] is None
        for row in agreement["adjudication_template"]["units"]
    )
    assert agreement["adjudication_template"]["adjudicator_id"] is None
    with pytest.raises(ValueError, match="actual third-person"):
        merge_annotations(
            dataset,
            frozen,
            a,
            b,
            tmp_path / "next.json",
            gold_path=tmp_path / "fake.json",
        )
    assert not (tmp_path / "fake.json").exists()


def test_merge_requires_every_third_person_resolution_and_seals_test_fixture(tmp_path):
    dataset, frozen, a, b = _setup(tmp_path)
    sheet_a = _fill_test_fixture(dataset, a, "test-only-a")
    _fill_test_fixture(dataset, b, "test-only-b")
    report = merge_annotations(
        dataset, frozen, a, b, tmp_path / "agreement-before.json"
    )
    decision = report["adjudication_template"]
    decision.update(
        adjudicator_id="test-only-judge",
        completed_by_human=True,
        independence_attested=True,
    )
    by_id = {u["unit_id"]: u for pair in sheet_a["pairs"] for u in pair["units"]}
    for row in decision["units"]:
        row.update(resolved=True, resolution=copy.deepcopy(by_id[row["unit_id"]]))
    path = tmp_path / "adjudication-fixture.json"
    gold, sealed = tmp_path / "fixture-gold.json", tmp_path / "fixture-gold.freeze.json"
    decision["units"][-1]["resolved"] = False
    _write(path, decision)
    with pytest.raises(ValueError, match="completed resolution"):
        merge_annotations(
            dataset,
            frozen,
            a,
            b,
            tmp_path / "bad-agree.json",
            adjudication_path=path,
            gold_path=gold,
            gold_freeze_path=sealed,
        )
    assert not gold.exists() and not sealed.exists()
    decision["units"][-1]["resolved"] = True
    decision["adjudicator_id"] = "test-only-a"
    _write(path, decision)
    with pytest.raises(ValueError, match="third human"):
        merge_annotations(
            dataset,
            frozen,
            a,
            b,
            tmp_path / "bad-agree.json",
            adjudication_path=path,
            gold_path=gold,
            gold_freeze_path=sealed,
        )
    decision["adjudicator_id"] = "test-only-judge"
    _write(path, decision)
    merge_annotations(
        dataset,
        frozen,
        a,
        b,
        tmp_path / "agreement-final.json",
        adjudication_path=path,
        gold_path=gold,
        gold_freeze_path=sealed,
    )
    assert validate_gold(load_json(gold), dataset, gold, sealed) == []
    assert verify_freeze(dataset, sealed)[0]
    tampered = load_json(gold)
    tampered["pairs"][0]["units"][0]["annotation_b"]["evidence_spans"][0][
        "start_char"
    ] = 999
    assert validate_gold(tampered, dataset, gold)
    _write(gold, tampered)
    assert not verify_freeze(dataset, sealed)[0]


def test_scorer_rejects_silent_duplicate_or_invalid_label():
    with pytest.raises(ValueError, match="duplicate predicted pair"):
        score([], [{"pair_id": "P1", "units": []}] * 2)
    with pytest.raises(ValueError, match="invalid predicted status"):
        score([], [{"pair_id": "P1", "units": [{"unit_id": "U1", "status": "typo"}]}])


def test_human_advertisement_anchor_requires_original_advertisement_evidence(tmp_path):
    dataset, _, a, _ = _setup(tmp_path)
    sheet = _fill_test_fixture(dataset, a, "test-only-a")
    pair = sheet["pairs"][0]
    unit = pair["units"][1]
    unit["evidence_spans"] = [
        span for span in unit["evidence_spans"] if span["document_id"] == "C"
    ]
    unit["status"] = "ONE_SIDED"
    original = next(
        p for p in load_json(dataset)["pairs"] if p["pair_id"] == pair["pair_id"]
    )
    assert any(
        "actual advertisement citation" in error
        for error in validate_review_record(unit, original)
    )
