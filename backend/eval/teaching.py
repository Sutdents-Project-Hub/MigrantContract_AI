"""Local field recognition on public teaching excerpts, with AI reference labels.

The two texts are parallel readings, not real recruitment / contract pairs.
Run from backend with the ignored local source snapshot. Never log source text.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

from app.engine import analyze
from app.ingest import ingest_pair
from app.local_extract import extract_local
from app.models import (
    Claim,
    CompareRequest,
    CompareResponse,
    DocumentInput,
    Subtype,
    Topic,
)

SNAPSHOT = Path("eval/data/raw/teaching-20261213.json")
DIGEST = "d91680f8d7950c20942c2d51abe570df85e02814ed723f194da43f33e7510597"
# Completed service in months: lower inclusive, upper exclusive, days granted.
BANDS = [(6, 12, 3), (12, 24, 7), (24, 36, 10), (36, 60, 14), (60, 120, 15)]


def compare(zh: str, en: str) -> CompareResponse:
    req = CompareRequest(
        same_job=True,
        topics=list(Topic),
        documents=[
            DocumentInput(
                role="advertisement", language="en", scope="selected_clauses", text=en
            ),
            DocumentInput(
                role="contract", language="zh-TW", scope="selected_clauses", text=zh
            ),
        ],
    )
    docs = ingest_pair(req)
    return analyze(req, docs, extract_local(req, docs))


def rows(result: CompareResponse, side: str, number: int) -> list[Claim]:
    return [
        claim
        for claim in result.claims
        if claim.document_id == side
        and any(
            span.paragraph_id == f"{side}{number:02}" and "quantity" in span.supports
            for span in claim.evidence_spans
        )
    ]


def score(data: dict[str, Any]) -> dict[str, Any]:
    form = compare("\n".join(data["form"][::2]), "\n".join(data["form"][1::2]))
    rest = compare(*data["rest"])
    leave = compare(*["\n".join(lines) for lines in data["leave"]])
    ok = {}
    controls = {}
    for side in ("A", "C"):
        for n, (topic, kind) in enumerate(
            ((Topic.INCOME, Subtype.UNKNOWN), (Topic.ACCOMMODATION, Subtype.COMBINED)),
            1,
        ):
            found = rows(form, side, n)
            ok[f"{side}-blank-{n}"] = (
                len(found) == 1
                and found[0].topic == topic
                and found[0].subtype == kind
                and found[0].quantity.kind == "unknown"
                and found[0].period.unit == "month"
                and found[0].period.count == "1"
            )
        for n in (3, 4):
            controls[f"{side}-unrelated-{n}"] = not rows(form, side, n)
        found = rows(rest, side, 1)
        ok[f"{side}-rest"] = (
            len(found) == 1
            and found[0].subtype == Subtype.REST
            and found[0].period.unit == "day"
            and found[0].period.count == "7"
            and found[0].quantity.kind == "exact"
            and found[0].quantity.value == "2"
        )
        for n, (low, high, days) in enumerate(BANDS, 2):
            found = rows(leave, side, n)
            ok[f"{side}-band-{n - 1}"] = (
                len(found) == 1
                and found[0].subtype == Subtype.LEAVE
                and found[0].quantity.kind == "exact"
                and found[0].quantity.value == str(days)
                and {c.kind: c.value for c in found[0].conditions}
                == {"service_month_start": str(low + 1), "service_month_end": str(high)}
                and {s.paragraph_id for s in found[0].evidence_spans}
                == {f"{side}01", f"{side}{n:02}"}
            )
    extra = sum(
        1
        for response in (form, rest, leave)
        for c in response.claims
        if sum("quantity" in s.supports for s in c.evidence_spans) != 1
    )
    return {
        "mode": "local",
        "reference": "AI",
        "rules": form.rules_version,
        "fields": f"{sum(ok.values())}/{len(ok)}",
        "excluded": f"{sum(controls.values())}/{len(controls)}",
        "misses": [key for key, value in (ok | controls).items() if not value],
        "unexpected_quantity_spans": extra,
        "blank_calculations": sum(
            bool(u.calculation or any(s.calculation for s in u.segments))
            for u in form.units
        ),
    }


if __name__ == "__main__":
    if (
        not SNAPSHOT.is_file()
        or hashlib.sha256(raw := SNAPSHOT.read_bytes()).hexdigest() != DIGEST
    ):
        raise SystemExit(
            "Teaching snapshot missing or changed. See docs/research-evaluation.md."
        )
    print(json.dumps(score(json.loads(raw))))
