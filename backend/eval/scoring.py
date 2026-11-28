"""Status-blind one-to-one alignment and honest, denominator-explicit metrics."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

STATUSES = [
    "CONSISTENT",
    "ONE_SIDED",
    "NOT_DIRECTLY_COMPARABLE",
    "COMPARABLE_DIFFERENCE",
    "INSUFFICIENT_OR_UNCERTAIN",
]


def validate_review_record(unit: dict[str, Any], pair: dict[str, Any]) -> list[str]:
    """Validate explicitly supplied annotation fields; never supply an answer."""
    errors: list[str] = []
    if unit.get("status") not in STATUSES:
        errors.append("a resolved five-state status is required")
    kind = unit.get("alignment_kind")
    if kind not in {"advertisement_anchor", "contract_only", "both_absent"}:
        errors.append("explicit alignment_kind required")
    elif _unit_kind(unit, pair) != kind:
        errors.append("source evidence/anchors disagree with alignment_kind")
    spans = unit.get("evidence_spans")
    if not isinstance(spans, list) or any(
        not isinstance(span, dict) or not _citation_valid(pair, span) for span in spans
    ):
        errors.append(
            "all citations must resolve to original paragraph character offsets"
        )
    elif kind != "both_absent" and not spans:
        errors.append("source evidence is required for every non-absence record")
    if isinstance(spans, list) and all(isinstance(span, dict) for span in spans):
        sides = {_source_side(span.get("document_id"), pair) for span in spans}
        if kind == "advertisement_anchor" and "A" not in sides:
            errors.append(
                "advertisement anchor requires an actual advertisement citation"
            )
        if kind == "contract_only" and sides != {"C"}:
            errors.append(
                "contract-only anchor requires only actual contract citations"
            )
        quote = unit.get("anchor_quote")
        if quote is not None and (
            not isinstance(quote, str)
            or not quote.strip()
            or not any(
                _source_side(span.get("document_id"), pair) == "A"
                and (quote in span.get("quote", "") or span.get("quote", "") in quote)
                for span in spans
            )
        ):
            errors.append("anchor_quote must overlap a cited advertisement passage")
    if kind == "both_absent" and (
        unit.get("status") != "INSUFFICIENT_OR_UNCERTAIN"
        or "BOTH_NOT_STATED" not in unit.get("reason_codes", [])
    ):
        errors.append("both_absent requires insufficient status and BOTH_NOT_STATED")
    if (
        unit.get("status")
        in {"CONSISTENT", "COMPARABLE_DIFFERENCE", "NOT_DIRECTLY_COMPARABLE"}
        and isinstance(spans, list)
        and {_source_side(span.get("document_id"), pair) for span in spans}
        != {"A", "C"}
    ):
        errors.append("bilateral judgments require evidence from both sources")
    if (
        not isinstance(unit.get("condition_key"), str)
        or not unit["condition_key"].strip()
    ):
        errors.append("explicit condition_key (including unknown/none) required")
    if (
        not isinstance(unit.get("conditions"), (dict, list))
        or not isinstance(unit.get("quantity"), dict)
        or not isinstance(unit.get("allowed_operations"), list)
    ):
        errors.append("explicit conditions, quantity and allowed_operations required")
    if unit.get("importance") not in {"ordinary", "important"}:
        errors.append("predefined importance is required")
    if not isinstance(unit.get("rationale"), str) or not unit["rationale"].strip():
        errors.append("human rationale is required")
    inspected = unit.get("inspected_paragraph_ids")
    for side in ("A", "C"):
        document = next(
            (
                d
                for d in pair["documents"]
                if d["role"] == ("advertisement" if side == "A" else "contract")
            ),
            None,
        )
        expected = {
            f"{side}{i:02d}"
            for i, _ in enumerate(
                (
                    m
                    for m in re.finditer(r"[^\r\n]+", (document or {}).get("text", ""))
                    if m.group().strip()
                ),
                1,
            )
        }
        if (
            not isinstance(inspected, dict)
            or not isinstance(inspected.get(side), list)
            or set(inspected[side]) != expected
        ):
            errors.append(f"complete {side} document-context inspection required")
    return errors


def validate_gold(
    gold: dict[str, Any],
    dataset_path: Path,
    gold_path: Path,
    freeze_path: Path | None = None,
) -> list[str]:
    errors = []
    if gold.get("review_status") != "human_adjudicated":
        errors.append("review_status is not human_adjudicated")
    if gold.get("split") != "candidate_test" or gold.get("gold_frozen") is not True:
        errors.append("candidate_test gold is not frozen")
    if (
        gold.get("dataset_sha256")
        != hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    ):
        errors.append("gold is not bound to the exact frozen dataset file")
    annotators = gold.get("annotators", [])
    ids = [a.get("annotator_id") if isinstance(a, dict) else a for a in annotators]
    ids = [x.strip() for x in ids if isinstance(x, str) and x.strip()]
    adjudicator = gold.get("adjudicator_id")
    if len(set(ids)) < 2:
        errors.append("two distinct non-empty annotator IDs are required")
    if (
        not isinstance(adjudicator, str)
        or not adjudicator.strip()
        or adjudicator.strip() in ids
    ):
        errors.append("independent adjudicator ID is required")
    if (
        gold.get("human_completion_attested") is not True
        or gold.get("independence_attested") is not True
    ):
        errors.append(
            "explicit human completion and independence attestations required"
        )
    if freeze_path is not None:
        try:
            manifest = json.loads(freeze_path.read_text(encoding="utf-8"))
            if (
                manifest.get("annotation_sha256")
                != hashlib.sha256(gold_path.read_bytes()).hexdigest()
            ):
                errors.append("frozen annotation hash mismatch")
        except (OSError, ValueError):
            errors.append("could not read gold freeze manifest")
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    dataset_test = {
        p["pair_id"]: p
        for p in dataset.get("pairs", [])
        if p.get("split") == "candidate_test"
    }
    pairs = gold.get("pairs")
    if not isinstance(pairs, list) or not pairs:
        errors.append("gold pairs are empty")
    else:
        gold_ids = {p.get("pair_id") for p in pairs}
        if gold_ids != set(dataset_test):
            errors.append("gold must include every candidate_test pair exactly once")
        if len(gold_ids) != len(pairs):
            errors.append("duplicate gold pair_id")
        fam_splits: dict[str, set[str]] = {}
        for pair in pairs:
            family, split = pair.get("family_id"), pair.get("split", gold.get("split"))
            if split != "candidate_test":
                errors.append(
                    f"gold pair {pair.get('pair_id')} is outside candidate_test"
                )
            source_pair = dataset_test.get(pair.get("pair_id"))
            if not source_pair or family != source_pair.get("family_id"):
                errors.append(f"family provenance mismatch for {pair.get('pair_id')}")
            fam_splits.setdefault(str(family), set()).add(str(split))
            expected_tasks = {
                t["unit_id"]: t["topic"]
                for t in (source_pair or {}).get("annotation_tasks", [])
            }
            units = pair.get("units", [])
            unit_ids = (
                [u.get("unit_id") for u in units] if isinstance(units, list) else []
            )
            if len(set(unit_ids)) != len(unit_ids):
                errors.append(f"duplicate unit_id in {pair.get('pair_id')}")
            if expected_tasks and (
                set(unit_ids) != set(expected_tasks)
                or any(
                    u.get("topic") != expected_tasks.get(u.get("unit_id"))
                    for u in units
                )
            ):
                errors.append(f"gold task roster mismatch for {pair.get('pair_id')}")
            if not isinstance(pair.get("units"), list) or not pair.get("units"):
                errors.append(f"gold pair {pair.get('pair_id')} has no units")
                continue
            for unit in pair["units"]:
                if source_pair:
                    errors.extend(
                        f"{unit.get('unit_id')}: {e}"
                        for e in validate_review_record(unit, source_pair)
                    )
                if unit.get("status") not in STATUSES:
                    errors.append(
                        f"invalid status in {pair.get('pair_id')}/{unit.get('unit_id')}"
                    )
                if unit.get("review_status") != "human_adjudicated":
                    errors.append(f"unit {unit.get('unit_id')} not adjudicated")
                evidence_spans = unit.get("evidence_spans", [])
                if not isinstance(evidence_spans, list):
                    errors.append(
                        f"unit {unit.get('unit_id')} evidence_spans must be a list"
                    )
                    evidence_spans = []
                elif source_pair and any(
                    not _citation_valid(source_pair, span) for span in evidence_spans
                ):
                    errors.append(
                        f"unit {unit.get('unit_id')} contains an invalid source citation"
                    )
                if (
                    unit.get("status") != "INSUFFICIENT_OR_UNCERTAIN"
                    and not evidence_spans
                ):
                    errors.append(
                        f"unit {unit.get('unit_id')} requires source evidence"
                    )
                annotation_a, annotation_b, adjudication = (
                    unit.get("annotation_a"),
                    unit.get("annotation_b"),
                    unit.get("adjudication"),
                )
                if (
                    not isinstance(annotation_a, dict)
                    or not isinstance(annotation_b, dict)
                    or not isinstance(adjudication, dict)
                ):
                    errors.append(
                        f"unit {unit.get('unit_id')} lacks independent annotation/adjudication records"
                    )
                else:
                    annotator_a, annotator_b = (
                        annotation_a.get("annotator_id"),
                        annotation_b.get("annotator_id"),
                    )
                    adjudicator_id = adjudication.get("adjudicator_id")
                    if (
                        annotator_a not in ids
                        or annotator_b not in ids
                        or annotator_a == annotator_b
                    ):
                        errors.append(
                            f"unit {unit.get('unit_id')} lacks two distinct identified annotators"
                        )
                    if adjudication.get("resolved") is not True:
                        errors.append(
                            f"unit {unit.get('unit_id')} adjudication is unresolved"
                        )
                    if adjudicator_id != adjudicator or adjudication.get(
                        "status"
                    ) != unit.get("status"):
                        errors.append(
                            f"unit {unit.get('unit_id')} adjudication identity/status mismatch"
                        )
                    if source_pair:
                        for record in (annotation_a, annotation_b, adjudication):
                            errors.extend(
                                f"{unit.get('unit_id')} review: {e}"
                                for e in validate_review_record(record, source_pair)
                            )
                        for field in (
                            "alignment_kind",
                            "anchor_quote",
                            "anchor_claim_id",
                            "contract_claim_ids",
                            "reason_codes",
                            "inspected_paragraph_ids",
                            "evidence_spans",
                            "condition_key",
                            "conditions",
                            "quantity",
                            "importance",
                            "rationale",
                            "allowed_operations",
                        ):
                            if adjudication.get(field) != unit.get(field):
                                errors.append(
                                    f"unit {unit.get('unit_id')} resolved {field} differs from adjudication"
                                )
                    if (
                        annotation_a.get("status") not in STATUSES
                        or annotation_b.get("status") not in STATUSES
                    ):
                        errors.append(
                            f"unit {unit.get('unit_id')} lacks both valid independent statuses"
                        )
        if any(len(x) > 1 for x in fam_splits.values()):
            errors.append("family leakage across gold splits")
    return errors


def _norm(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().casefold())


def _condition(unit: dict[str, Any]) -> str:
    value = (
        unit.get("condition_key")
        or unit.get("conditions")
        or unit.get("applicability")
        or ""
    )
    if not value and isinstance(unit.get("basis"), dict):
        condition_rows: list[dict[str, Any]] = []
        for side, claims in unit["basis"].items():
            if isinstance(claims, list):
                for claim in claims:
                    if isinstance(claim, dict):
                        claim_conditions = claim.get("conditions", [])
                        if isinstance(claim_conditions, list):
                            condition_rows.extend(
                                {"side": side, **condition}
                                for condition in claim_conditions
                                if isinstance(condition, dict)
                            )
        if condition_rows:
            value = condition_rows
    if not value and isinstance(unit.get("segments"), list):
        value = [
            {
                "start_month": segment.get("start_month"),
                "end_month": segment.get("end_month"),
            }
            for segment in unit["segments"]
            if isinstance(segment, dict)
        ]
    if isinstance(value, (dict, list)):
        return json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
    return _norm(value)


def _source_side(document_id: Any, pair: dict[str, Any] | None) -> str | None:
    value = str(document_id or "")
    if value in {"A", "C"}:
        return value
    for document in (pair or {}).get("documents", []):
        if value == document.get("document_id") or value == document.get("id"):
            if document.get("role") == "advertisement" or document.get("id") == "A":
                return "A"
            if document.get("role") == "contract" or document.get("id") == "C":
                return "C"
    return None


def _unit_kind(unit: dict[str, Any], pair: dict[str, Any] | None) -> str:
    spans = unit.get("evidence_spans", [])
    sides = {_source_side(span.get("document_id"), pair) for span in spans}
    sides.discard(None)
    reasons = set(unit.get("reason_codes", []))
    explicit_absent = (
        unit.get("alignment_kind") == "both_absent"
        or unit.get("both_not_stated") is True
        or "BOTH_NOT_STATED" in reasons
    )
    has_ad = bool(
        unit.get("anchor_claim_id")
        or unit.get("other_ad_claim_ids")
        or "A" in sides
        or unit.get("anchor_quote")
        or unit.get("anchor_text")
    )
    has_contract = bool(unit.get("contract_claim_ids") or "C" in sides)
    if explicit_absent:
        return (
            "both_absent"
            if not has_ad and not has_contract and not spans
            else "unanchored"
        )
    if not has_ad and has_contract:
        return "contract_only"
    if has_ad:
        return "advertisement_anchor"
    return "unanchored"


def _valid_span_identity(
    span: dict[str, Any], pair: dict[str, Any] | None
) -> tuple[str, str, int, int, str] | None:
    side = _source_side(span.get("document_id"), pair)
    paragraph_id = span.get("paragraph_id")
    match = re.fullmatch(r"([AC])(\d{2,})", str(paragraph_id or ""))
    start, end, quote = span.get("start_char"), span.get("end_char"), span.get("quote")
    if side is None or match is None or match.group(1) != side:
        return None
    if (
        isinstance(start, bool)
        or isinstance(end, bool)
        or not isinstance(start, int)
        or not isinstance(end, int)
        or start < 0
        or end <= start
        or not isinstance(quote, str)
        or not quote
        or not _citation_valid(pair, span)
    ):
        return None
    return side, str(paragraph_id), start, end, _norm(quote)


def _span_overlap(
    left: dict[str, Any], right: dict[str, Any], pair: dict[str, Any] | None
) -> bool:
    a, b = _valid_span_identity(left, pair), _valid_span_identity(right, pair)
    if a is None or b is None or a[:2] != b[:2]:
        return False
    if a[2] < b[3] and b[2] < a[3]:
        return True
    return bool(a[4] and b[4] and (a[4] in b[4] or b[4] in a[4]))


def _anchor_quotes(unit: dict[str, Any], pair: dict[str, Any] | None) -> list[str]:
    quotes = [unit.get("anchor_quote"), unit.get("anchor_text")]
    quotes.extend(
        span.get("quote") if _citation_valid(pair, span) else None
        for span in unit.get("evidence_spans", [])
        if _source_side(span.get("document_id"), pair) == "A"
    )
    return [
        _norm(quote) for quote in quotes if isinstance(quote, str) and quote.strip()
    ]


def _weight(
    gold: dict[str, Any], pred: dict[str, Any], pair: dict[str, Any] | None
) -> int:
    if _norm(gold.get("topic")) != _norm(pred.get("topic")):
        return 0
    gold_kind, pred_kind = _unit_kind(gold, pair), _unit_kind(pred, pair)
    if gold_kind != pred_kind or gold_kind == "unanchored":
        return 0
    if gold_kind == "both_absent":
        base = 40
    else:
        side = "C" if gold_kind == "contract_only" else "A"
        gold_spans = [
            span
            for span in gold.get("evidence_spans", [])
            if _source_side(span.get("document_id"), pair) == side
        ]
        pred_spans = [
            span
            for span in pred.get("evidence_spans", [])
            if _source_side(span.get("document_id"), pair) == side
        ]
        overlap = any(_span_overlap(a, b, pair) for a in gold_spans for b in pred_spans)
        qgold = (
            _anchor_quotes(gold, pair)
            if side == "A"
            else [
                _norm(span.get("quote"))
                for span in gold_spans
                if span.get("quote") and _citation_valid(pair, span)
            ]
        )
        qpred = (
            _anchor_quotes(pred, pair)
            if side == "A"
            else [
                _norm(span.get("quote"))
                for span in pred_spans
                if span.get("quote") and _citation_valid(pair, span)
            ]
        )
        quote_overlap = any(
            a and b and (a in b or b in a) for a in qgold for b in qpred
        )
        gold_ids = (
            [gold.get("anchor_claim_id")]
            if side == "A"
            else gold.get("contract_claim_ids", [])
        )
        pred_ids = (
            [pred.get("anchor_claim_id")]
            if side == "A"
            else pred.get("contract_claim_ids", [])
        )
        same_id = bool(
            set(str(i) for i in gold_ids if i) & set(str(i) for i in pred_ids if i)
        )
        # Claim IDs are only a tie-breaker once a source quote/span anchors the
        # pair; an ID match alone must never make unrelated units match.
        if not (overlap or quote_overlap):
            return 0
        base = 100 if overlap else 80
        if same_id:
            base += 5
    return base + (15 if _condition(gold) == _condition(pred) else 0)


def _citation_valid(pair: dict[str, Any] | None, span: dict[str, Any]) -> bool:
    if not pair:
        return False
    side = _source_side(span.get("document_id"), pair)
    if side is None:
        return False
    document = next(
        (
            d
            for d in pair.get("documents", [])
            if d.get("role") == ("advertisement" if side == "A" else "contract")
            or d.get("id") == side
        ),
        None,
    )
    if document is None:
        return False
    pid_match = re.fullmatch(r"([AC])(\d{2,})", str(span.get("paragraph_id") or ""))
    if pid_match is None or pid_match.group(1) != side:
        return False
    paragraph_index = int(pid_match.group(2)) - 1
    paragraphs = [
        match.group(0)
        for match in re.finditer(r"[^\r\n]+", document.get("text", ""))
        if match.group(0).strip()
    ]
    if paragraph_index < 0 or paragraph_index >= len(paragraphs):
        return False
    start, end, quote = span.get("start_char"), span.get("end_char"), span.get("quote")
    return (
        isinstance(start, int)
        and not isinstance(start, bool)
        and isinstance(end, int)
        and not isinstance(end, bool)
        and start >= 0
        and end > start
        and end <= len(paragraphs[paragraph_index])
        and isinstance(quote, str)
        and bool(quote)
        and paragraphs[paragraph_index][start:end] == quote
    )


def _assign(
    gold: list[dict[str, Any]],
    pred: list[dict[str, Any]],
    pair: dict[str, Any] | None = None,
) -> list[tuple[int, int]]:
    """Polynomial maximum-cardinality, then maximum-weight bipartite matching."""
    n, real_m = len(gold), len(pred)
    if not n or not real_m:
        return []
    raw = [[_weight(g, p, pair) for p in pred] for g in gold]
    max_edge = max((weight for row in raw for weight in row), default=0)
    if max_edge == 0:
        return []
    base = (max_edge + 1) * (min(n, real_m) + 1)
    m = real_m + n
    weights = [
        [base + weight if weight else 0 for weight in row] + [0] * n for row in raw
    ]
    # Hungarian algorithm for rectangular minimum-cost assignment; zero-weight
    # dummy columns leave gold units unmatched.
    u, v, assigned, way = [0] * (n + 1), [0] * (m + 1), [0] * (m + 1), [0] * (m + 1)
    for i in range(1, n + 1):
        assigned[0] = i
        j0 = 0
        infinity = 10**18
        minimum = [infinity] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = assigned[j0], infinity, 0
            for j in range(1, m + 1):
                if used[j]:
                    continue
                current = -weights[i0 - 1][j - 1] - u[i0] - v[j]
                if current < minimum[j]:
                    minimum[j], way[j] = current, j0
                if minimum[j] < delta:
                    delta, j1 = minimum[j], j
            for j in range(m + 1):
                if used[j]:
                    u[assigned[j]] += delta
                    v[j] -= delta
                else:
                    minimum[j] -= delta
            j0 = j1
            if assigned[j0] == 0:
                break
        while True:
            j1 = way[j0]
            assigned[j0] = assigned[j1]
            j0 = j1
            if j0 == 0:
                break
    return [
        (assigned[j] - 1, j - 1)
        for j in range(1, real_m + 1)
        if assigned[j] and raw[assigned[j] - 1][j - 1] > 0
    ]


def score(
    gold_pairs: list[dict[str, Any]], predicted_pairs: list[dict[str, Any]]
) -> dict[str, Any]:
    for label, pairs in (("gold", gold_pairs), ("predicted", predicted_pairs)):
        pair_ids = [p["pair_id"] for p in pairs]
        if len(set(pair_ids)) != len(pair_ids):
            raise ValueError(
                f"duplicate {label} pair_id would silently discard records"
            )
        for pair in pairs:
            unit_ids = [u.get("unit_id") for u in pair.get("units", [])]
            if len(set(unit_ids)) != len(unit_ids):
                raise ValueError(f"duplicate {label} unit_id")
            if any(
                unit.get("status") not in STATUSES for unit in pair.get("units", [])
            ):
                raise ValueError(f"invalid {label} status; refusing silent relabeling")
    gold_by_id = {p["pair_id"]: p for p in gold_pairs}
    pred_by_id = {p["pair_id"]: p for p in predicted_pairs}
    matrix = {
        s: {p: 0 for p in STATUSES + ["MISSING", "EXTRA"]} for s in STATUSES + ["EXTRA"]
    }
    matches: list[dict[str, Any]] = []
    unmatched_gold: list[dict[str, Any]] = []
    extras: list[dict[str, Any]] = []
    evidence_eligible = 0
    evidence_covered = 0
    answerable_gold = sum(
        u.get("status") != "INSUFFICIENT_OR_UNCERTAIN"
        for pair in gold_pairs
        for u in pair.get("units", [])
    )
    answerable_covered = 0
    completed_gold = 0
    technical_refusals = 0
    for pair_id, gp in gold_by_id.items():
        pp = pred_by_id.get(pair_id, {"pair_id": pair_id, "units": []})
        gu, pu = gp.get("units", []), pp.get("units", [])
        assignment = _assign(gu, pu, gp)
        gmatched, pmatched = {g for g, _ in assignment}, {p for _, p in assignment}
        for gi, pi in assignment:
            g, p = gu[gi], pu[pi]
            expected, actual = g.get("status"), p.get("status")
            actual = actual if actual in STATUSES else "INSUFFICIENT_OR_UNCERTAIN"
            if expected not in STATUSES:
                raise ValueError(f"gold unit has invalid status: {expected!r}")
            matrix[expected][actual] += 1
            if expected != "INSUFFICIENT_OR_UNCERTAIN":
                if actual != "INSUFFICIENT_OR_UNCERTAIN":
                    answerable_covered += 1
            if actual != "INSUFFICIENT_OR_UNCERTAIN":
                completed_gold += 1
            reason_codes = set(p.get("reason_codes", []))
            technical_refusals += bool(
                reason_codes
                & {"MODEL_ABSTAIN", "EVIDENCE_INVALID", "SOURCE_INCOMPLETE"}
            )
            gold_spans = g.get("evidence_spans", [])
            if gold_spans:
                evidence_eligible += 1
                if any(
                    _span_overlap(a, b, gp)
                    for a in gold_spans
                    for b in p.get("evidence_spans", [])
                ):
                    evidence_covered += 1
            matches.append(
                {
                    "pair_id": pair_id,
                    "gold_unit_id": g.get("unit_id"),
                    "pred_unit_id": p.get("unit_id"),
                    "gold_status": expected,
                    "predicted_status": actual,
                    "correct": expected == actual,
                    "gold_evidence_spans": g.get("evidence_spans", []),
                    "predicted_evidence_spans": p.get("evidence_spans", []),
                    "gold_reason_codes": g.get("reason_codes", []),
                    "predicted_reason_codes": p.get("reason_codes", []),
                }
            )
        for gi, g in enumerate(gu):
            if gi not in gmatched:
                matrix[g.get("status")]["MISSING"] += 1
                unmatched_gold.append({"pair_id": pair_id, **g})
        for pi, p in enumerate(pu):
            if pi not in pmatched:
                matrix["EXTRA"][
                    p.get("status") if p.get("status") in STATUSES else "EXTRA"
                ] += 1
                extras.append({"pair_id": pair_id, **p})
    for pair_id, pp in pred_by_id.items():
        if pair_id not in gold_by_id:
            for p in pp.get("units", []):
                matrix["EXTRA"][
                    p.get("status") if p.get("status") in STATUSES else "EXTRA"
                ] += 1
                extras.append({"pair_id": pair_id, **p})
    n = sum(sum(row.values()) for label, row in matrix.items() if label != "EXTRA")
    correct = sum(m["correct"] for m in matches)
    per_class = {}
    f1_values = []
    for s in STATUSES:
        tp = matrix[s][s]
        gold_n = sum(matrix[s].values())
        pred_n = sum(matrix[row].get(s, 0) for row in matrix)
        precision = tp / pred_n if pred_n else None
        recall = tp / gold_n if gold_n else None
        f1 = (
            0.0
            if gold_n and (precision is None or recall == 0)
            else 2 * precision * recall / (precision + recall)
            if precision is not None and recall is not None and precision + recall
            else None
        )
        if f1 is not None:
            f1_values.append(f1)
        per_class[s] = {
            "support": gold_n,
            "predicted": pred_n,
            "precision": precision,
            "recall": recall,
            "f1": f1,
        }
    important = [
        (p.get("pair_id"), u)
        for p in gold_pairs
        for u in p.get("units", [])
        if u.get("importance") == "important"
        and u.get("status") == "COMPARABLE_DIFFERENCE"
    ]
    important_ids = {(pair_id, unit.get("unit_id")) for pair_id, unit in important}
    important_matches = [
        m for m in matches if (m["pair_id"], m.get("gold_unit_id")) in important_ids
    ]
    important_found = sum(
        m["predicted_status"] == "COMPARABLE_DIFFERENCE" for m in important_matches
    )
    false_reassurance = sum(
        m["predicted_status"] == "CONSISTENT" for m in important_matches
    )
    gold_docs = {p["pair_id"]: p for p in gold_pairs}
    predicted_docs = {p["pair_id"]: p for p in predicted_pairs}
    refs = [
        (p.get("pair_id"), e)
        for p in predicted_pairs
        for u in p.get("units", [])
        for e in u.get("evidence_spans", [])
    ]
    valid_refs = sum(
        _citation_valid(gold_docs.get(pair_id) or predicted_docs.get(pair_id), e)
        for pair_id, e in refs
    )
    return {
        "denominators": {
            "gold_units": n,
            "matched_units": len(matches),
            "missing_units": len(unmatched_gold),
            "extra_units": len(extras),
            "predicted_evidence_spans": len(refs),
        },
        "metrics": {
            "accuracy": {
                "numerator": correct,
                "denominator": n,
                "value": correct / n if n else None,
            },
            "macro_f1": {
                "classes": sum(v["f1"] is not None for v in per_class.values()),
                "value": sum(f1_values) / len(f1_values) if f1_values else None,
            },
            "comparable_difference_precision": {
                "numerator": matrix["COMPARABLE_DIFFERENCE"]["COMPARABLE_DIFFERENCE"],
                "denominator": per_class["COMPARABLE_DIFFERENCE"]["predicted"],
                "value": per_class["COMPARABLE_DIFFERENCE"]["precision"],
            },
            "comparable_difference_recall": {
                "numerator": matrix["COMPARABLE_DIFFERENCE"]["COMPARABLE_DIFFERENCE"],
                "denominator": per_class["COMPARABLE_DIFFERENCE"]["support"],
                "value": per_class["COMPARABLE_DIFFERENCE"]["recall"],
            },
            "important_difference_miss_rate": {
                "numerator": len(important) - important_found,
                "denominator": len(important),
                "value": (len(important) - important_found) / len(important)
                if important
                else None,
            },
            "important_difference_false_reassurance_rate": {
                "numerator": false_reassurance,
                "denominator": len(important),
                "value": false_reassurance / len(important) if important else None,
            },
            "citation_location_presence": {
                "numerator": valid_refs,
                "denominator": len(refs),
                "value": valid_refs / len(refs) if refs else None,
            },
            "evidence_unit_coverage": {
                "numerator": evidence_covered,
                "denominator": evidence_eligible,
                "value": evidence_covered / evidence_eligible
                if evidence_eligible
                else None,
            },
            "total_completion_coverage": {
                "numerator": completed_gold,
                "denominator": n,
                "value": completed_gold / n if n else None,
            },
            "answerable_coverage": {
                "numerator": answerable_covered,
                "denominator": answerable_gold,
                "value": answerable_covered / answerable_gold
                if answerable_gold
                else None,
            },
            "technical_refusal_units": {
                "numerator": technical_refusals,
                "denominator": n,
                "value": technical_refusals / n if n else None,
            },
        },
        "per_class": per_class,
        "confusion_matrix": matrix,
        "matches": matches,
        "missing": unmatched_gold,
        "extra": extras,
        "major_misses": (
            [
                {
                    "error_kind": "false_reassurance"
                    if m["predicted_status"] == "CONSISTENT"
                    else "misclassified",
                    **m,
                }
                for m in matches
                if (m["pair_id"], m.get("gold_unit_id")) in important_ids
                and m["predicted_status"] != "COMPARABLE_DIFFERENCE"
            ]
            + [
                {"error_kind": "missing", **g}
                for g in unmatched_gold
                if g.get("importance") == "important"
            ]
        ),
        "error_audit": (
            [{"kind": "miss", "gold_unit": g} for g in unmatched_gold]
            + [{"kind": "extra", "pred_unit": p} for p in extras]
            + [{"kind": "status_mismatch", **m} for m in matches if not m["correct"]]
        ),
    }
