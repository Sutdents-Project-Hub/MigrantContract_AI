"""Check bilingual topics, rates, and reference ceilings in the 2021 handbook."""

import hashlib
import json
from pathlib import Path

from app.models import Claim, Subtype, Topic
from eval.teaching import compare

SNAPSHOT = Path("eval/data/raw/handbook-20261213.json")
DIGEST = "5a8afc1dc82ad9cf709ace1d8e4b5e6b6e6f31424eb26f93c0ef2b2fe4010d01"
TOPICS = [Topic.INCOME, Topic.REGULAR_REST, Topic.ANNUAL_LEAVE, Topic.ACCOMMODATION]


def recognized(c: Claim, topic: Topic) -> bool:
    if c.topic != topic or not c.evidence_spans:
        return False
    if topic == Topic.ACCOMMODATION:
        return (
            c.subtype == Subtype.COMBINED
            and c.quantity.kind == "max"
            and c.quantity.upper == "5000"
        )
    if topic == Topic.REGULAR_REST:
        return (
            c.quantity.value == "2"
            and c.quantity.kind == "exact"
            and c.period.unit == "day"
            and c.period.count == "7"
        )
    return c.quantity.kind == "unknown"


def score(data: list[list[str]]) -> dict[str, object]:
    misses = []
    unsafe = 0
    for (zh, en), topic in zip(data, TOPICS, strict=True):
        result = compare(zh, en)
        for side in ("A", "C"):
            claims = [c for c in result.claims if c.document_id == side]
            if len(claims) != 1 or not recognized(claims[0], topic):
                misses.append(f"{side}-{topic.value}")
        unsafe += sum(
            bool(u.calculation or any(s.calculation for s in u.segments))
            for u in result.units
        )
    return {
        "mode": "local",
        "reference": "AI",
        "fields": f"{8 - len(misses)}/8",
        "misses": misses,
        "unexpected_calculations": unsafe,
    }


if __name__ == "__main__":
    if (
        not SNAPSHOT.is_file()
        or hashlib.sha256(raw := SNAPSHOT.read_bytes()).hexdigest() != DIGEST
    ):
        raise SystemExit(
            "Handbook snapshot missing or changed. See docs/research-evaluation.md."
        )
    print(json.dumps(score(json.loads(raw))))
