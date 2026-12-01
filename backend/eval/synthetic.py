"""Deterministic fictional challenge-pair generator; never emits gold labels."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

GENERATOR_VERSION = "synthetic-pairs-v1"
SPLIT_RULE = "first four family IDs are dev; remaining eight are candidate_test"

# Each pair is a distinct fictional source/layout family. Labels are hypotheses for
# annotation only, never valid scoring gold. Text is newly authored, not sourced.
CASES: list[dict[str, Any]] = [
    {
        "id": "P01",
        "family": "F01-base-same",
        "split": "dev",
        "topic": "income",
        "subtype": "base_salary",
        "draft_status": "CONSISTENT",
        "ad": "Factory A offers a guaranteed gross base salary of TWD 34,000 per full month. Overtime is paid separately.",
        "contract": "每月基本工資為新臺幣 34,000 元，為扣除前金額。加班費另行計算。",
    },
    {
        "id": "P02",
        "family": "F02-base-lower",
        "split": "dev",
        "topic": "income",
        "subtype": "base_salary",
        "draft_status": "COMPARABLE_DIFFERENCE",
        "ad": "Factory B guarantees a gross base salary of TWD 36,000 for each full month.",
        "contract": "每月基本工資為新臺幣 33,000 元，適用於完整工作月。",
    },
    {
        "id": "P03",
        "family": "F03-food-one-sided",
        "split": "dev",
        "topic": "food",
        "subtype": "food_fee",
        "draft_status": "ONE_SIDED",
        "ad": "Meals are provided in the factory cafeteria. No meal charge is stated in this excerpt.",
        "contract": "受僱人每月另行支付新臺幣 1,000 元作為伙食費。",
    },
    {
        "id": "P04",
        "family": "F04-max-v-base",
        "split": "dev",
        "topic": "income",
        "subtype": "total_earnings",
        "draft_status": "NOT_DIRECTLY_COMPARABLE",
        "ad": "Monthly earnings may reach TWD 45,000 when overtime is available.",
        "contract": "Guaranteed gross monthly base salary is TWD 34,000. Overtime is paid separately.",
    },
    {
        "id": "P05",
        "family": "F05-missing-attachment",
        "split": "candidate_test",
        "topic": "accommodation",
        "subtype": "accommodation_fee",
        "draft_status": "INSUFFICIENT_OR_UNCERTAIN",
        "ad": "Housing is provided. See the attached accommodation schedule for the monthly charge.",
        "contract": "住宿費每月新臺幣 1,500 元。",
        "missing_attachment": True,
    },
    {
        "id": "P06",
        "family": "F06-accommodation-payment",
        "split": "candidate_test",
        "topic": "accommodation",
        "subtype": "accommodation_fee",
        "draft_status": "COMPARABLE_DIFFERENCE",
        "ad": "Accommodation is free for the full contract period.",
        "contract": "第 1 至第 3 個月住宿免費。自第 4 個月起，每月另行支付新臺幣 2,000 元住宿費。",
    },
    {
        "id": "P07",
        "family": "F07-staged-fee",
        "split": "candidate_test",
        "topic": "accommodation",
        "subtype": "accommodation_fee",
        "draft_status": "COMPARABLE_DIFFERENCE",
        "ad": "The employer covers accommodation costs for the whole contract.",
        "contract": "The worker is charged TWD 1,800 per month for accommodation from the first month.",
    },
    {
        "id": "P08",
        "family": "F08-weekly-rest",
        "split": "candidate_test",
        "topic": "regular_rest",
        "subtype": "regular_day_off",
        "draft_status": "CONSISTENT",
        "ad": "The worker receives one rest day in every seven-day period.",
        "contract": "每七日週期提供一日例假。",
    },
    {
        "id": "P09",
        "family": "F09-contract-only-leave",
        "split": "candidate_test",
        "topic": "annual_leave",
        "subtype": "paid_annual_leave",
        "draft_status": "ONE_SIDED",
        "ad": "This recruitment excerpt does not state annual leave terms.",
        "contract": "工作滿一年後，享有七日特別休假。",
    },
    {
        "id": "P10",
        "family": "F10-currency",
        "split": "candidate_test",
        "topic": "income",
        "subtype": "base_salary",
        "draft_status": "NOT_DIRECTLY_COMPARABLE",
        "ad": "Guaranteed gross base salary: TWD 34,000 per month.",
        "contract": "每月保證基本工資為 USD 1,100。",
    },
    {
        "id": "P11",
        "family": "F11-condition-unclear",
        "split": "candidate_test",
        "topic": "income",
        "subtype": "base_salary",
        "draft_status": "INSUFFICIENT_OR_UNCERTAIN",
        "ad": "After the probation period, monthly base salary is TWD 35,000.",
        "contract": "Monthly base salary is TWD 32,000 during the trial period and TWD 35,000 later. The trial period length is not stated.",
    },
    {
        "id": "P12",
        "family": "F12-combined-fee",
        "split": "candidate_test",
        "topic": "accommodation",
        "subtype": "accommodation_fee",
        "draft_status": "NOT_DIRECTLY_COMPARABLE",
        "ad": "Accommodation is provided at no charge.",
        "contract": "每月另行收取新臺幣 2,500 元餐宿合計費用，未分別列出餐費與住宿費。",
    },
]


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def generated_payload(seed: int = 20261127, *, version: str = "v1") -> dict[str, Any]:
    if version == "v2":
        from .synthetic_v2 import generated_v2

        return generated_v2(seed)
    if version == "v3":
        from .synthetic_v3 import generated_v3

        return generated_v3(seed)
    if version == "v4":
        from .synthetic_v4 import generated_v4

        return generated_v4(seed)
    if version != "v1":
        raise ValueError("generator version must be v1, v2, v3 or v4")
    if seed != 20261127:
        raise ValueError("This frozen draft generator supports only seed 20261127")
    pairs = []
    for case in CASES:
        ad_doc = {
            "document_id": f"{case['id']}-A",
            "role": "advertisement",
            "language": "en",
            "text": case["ad"],
        }
        contract_doc = {
            "document_id": f"{case['id']}-C",
            "role": "contract",
            "language": "zh-TW"
            if any("\u4e00" <= c <= "\u9fff" for c in case["contract"])
            else "en",
            "text": case["contract"],
        }
        pairs.append(
            {
                "pair_id": case["id"],
                "family_id": case["family"],
                "split": case["split"],
                "source_type": "synthetic_draft",
                "source": "newly authored fictional control scenario; no real employer or worker",
                "selected_topics": [case["topic"]],
                "generator": GENERATOR_VERSION,
                "documents": [ad_doc, contract_doc],
                "document_sha256": {
                    ad_doc["document_id"]: _sha(ad_doc["text"]),
                    contract_doc["document_id"]: _sha(contract_doc["text"]),
                },
                "draft_annotation": {
                    "review_status": "synthetic_draft_not_gold",
                    "topic": case["topic"],
                    "subtype": case["subtype"],
                    "draft_status_hypothesis": case["draft_status"],
                    "importance": "unreviewed",
                    "evidence_quotes": [case["ad"], case["contract"]],
                    "annotator_id": None,
                    "reason": "Machine/engineering-authored hypothesis; requires independent bilingual review and adjudication.",
                },
                "conditions": {
                    "missing_attachment": bool(case.get("missing_attachment", False)),
                    "scope": "synthetic fictional factory scenario",
                },
            }
        )
    core = {
        "schema_version": 1,
        "seed": seed,
        "generator": GENERATOR_VERSION,
        "split_rule": SPLIT_RULE,
        "pairs": pairs,
    }
    core["content_sha256"] = _sha(
        json.dumps(core, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    )
    return core


def generate(
    output: Path, seed: int = 20261127, *, version: str = "v1"
) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(
            "dataset output already exists; choose a new versioned path"
        )
    payload = generated_payload(seed, version=version)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return payload
