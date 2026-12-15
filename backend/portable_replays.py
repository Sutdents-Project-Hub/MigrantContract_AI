"""Rebuild evidence only from the public, fictional examples shipped in app.example."""

import json
from pathlib import Path

from app.example import example_scenarios
from app.ingest import ingest_pair
from app.replay import ReplayBundle


def teaching_replays() -> list[ReplayBundle]:
    directory = Path(__file__).resolve().with_name("teaching_replays")
    bundles = []
    for example in example_scenarios():
        key, request = example["id"], example["request"]
        data = json.loads((directory / f"{key}.json").read_text(encoding="utf-8"))
        docs = ingest_pair(request)
        if (
            data["scenario_id"] != key
            or data["document_hashes"] != [d.sha256 for d in docs]
            or data["provenance"]["publishable_demo"] is not True
        ):
            raise ValueError("Invalid teaching replay")
        data["provenance"]["source_id"] = f"teaching-{key}-20261130"
        paragraphs = {(d.id, p.id): p.text for d in docs for p in d.paragraphs}
        rows = (
            data["extraction"]["claims"] + data["direct_baseline"]["judgment"]["units"]
        )
        for row in rows:
            for span in row["evidence_spans"]:
                text = paragraphs[span["document_id"], span["paragraph_id"]]
                start, end = span["start_char"], span["end_char"]
                if not 0 <= start < end <= len(text):
                    raise ValueError("Invalid teaching evidence")
                span["quote"] = text[start:end]
        bundles.append(
            ReplayBundle(documents=request.documents, topics=request.topics, **data)
        )
    return bundles
