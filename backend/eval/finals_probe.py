"""AI 設計與標註的離線合成挑戰，非人工 gold。從 backend 執行 python -m eval.finals_probe。

每對文件按指定主題各出一列，沒有分期。全列及所有子段都要符合標註。
所有預定差異都算重大，漏報看有無報出差異，誤判一致與算錯差額另計。
無法比較、單邊或資料不足時禁止算差額。這批題都沒有可計算的扣款小計。
"""

import asyncio
import hashlib
import json
from collections import Counter
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
from typing import Literal

import httpx

from app.models import (
    Calculation,
    CompareRequest,
    CompareResponse,
    ComparisonUnit,
    DocumentInput,
    Segment,
    Status,
    Topic,
)

PAY = Topic.INCOME
ROOM = Topic.ACCOMMODATION
MEAL = Topic.FOOD
REST = Topic.REGULAR_REST
LEAVE = Topic.ANNUAL_LEAVE

MATCH = Status.CONSISTENT
DIFF = Status.COMPARABLE_DIFFERENCE
UNLIKE = Status.NOT_DIRECTLY_COMPARABLE
UNCLEAR = Status.INSUFFICIENT_OR_UNCERTAIN
ONE = Status.ONE_SIDED


@dataclass(frozen=True)
class Expected:
    topic: Topic
    status: Status
    # 依文件順序填招募、契約的數字。金額皆為新臺幣，假日以天計。
    values: tuple[int, int] | None = None
    one_side: Literal["A", "C"] | None = None


@dataclass(frozen=True)
class Case:
    id: str
    ad: str
    contract: str
    expected: tuple[Expected, ...]

    def request(self) -> CompareRequest:
        return CompareRequest(
            same_job=True,
            mode="local",
            cloud_consent=False,
            direct_baseline=False,
            topics=[item.topic for item in self.expected],
            documents=[
                DocumentInput(
                    role="advertisement", language="en", scope="full", text=self.ad
                ),
                DocumentInput(
                    role="contract", language="zh-TW", scope="full", text=self.contract
                ),
            ],
        )


CASES = (
    Case(
        "P1",
        "Monthly base salary: TWD 38,250 before tax.",
        "每月稅前基本薪資為新臺幣 36,750 元。",
        (Expected(PAY, DIFF, (38250, 36750)),),
    ),
    Case(
        "P2",
        "Job 815. Basic pay per month is NT$32,480.",
        "職缺編號 815。每月底薪為新臺幣 33,080 元。",
        (Expected(PAY, DIFF, (32480, 33080)),),
    ),
    Case(
        "P3",
        "The fixed monthly base wage is 36,210 NTD.",
        "每月固定基本工資為新臺幣 36,210 元。",
        (Expected(PAY, MATCH, (36210, 36210)),),
    ),
    Case(
        "P4",
        "Monthly total earnings including overtime: TWD 41,650.",
        "每月底薪為新臺幣 41,650 元，不含加班費。",
        (Expected(PAY, UNLIKE),),
    ),
    Case(
        "P5",
        "Gross monthly base salary is TWD 39,850.",
        "每月稅後基本薪資為新臺幣 37,900 元。",
        (Expected(PAY, UNLIKE),),
    ),
    Case(
        "H1",
        "Workers pay a monthly dormitory fee of TWD 1,350.",
        "勞工每月支付住宿費新臺幣 2,050 元。",
        (Expected(ROOM, DIFF, (1350, 2050)),),
    ),
    Case(
        "H2",
        "Housing in building 9 costs the worker NT$2,600 per month.",
        "第 9 棟宿舍每月向勞工收取住宿費新臺幣 1,850 元。",
        (Expected(ROOM, DIFF, (2600, 1850)),),
    ),
    Case(
        "H3",
        "The worker pays TWD 1,730 a month for lodging.",
        "受僱人每月負擔宿舍費新臺幣 1,730 元。",
        (Expected(ROOM, MATCH, (1730, 1730)),),
    ),
    Case(
        "H4",
        "Accommodation is not free. The fee has yet to be set.",
        "住宿不免費，金額待訂。",
        (Expected(ROOM, UNCLEAR),),
    ),
    Case(
        "H5",
        "Accommodation fee: USD 65 per month.",
        "住宿費每月新臺幣 2,100 元。",
        (Expected(ROOM, UNLIKE),),
    ),
    Case(
        "F1",
        "The monthly meal fee is TWD 1,240.",
        "每月伙食費為新臺幣 1,680 元。",
        (Expected(MEAL, DIFF, (1240, 1680)),),
    ),
    Case(
        "F2",
        "Workers pay NT$95 per day for meals.",
        "勞工每日支付伙食費新臺幣 80 元。",
        (Expected(MEAL, DIFF, (95, 80)),),
    ),
    Case(
        "F3",
        "Food costs the employee 1,460 NTD each month.",
        "員工每月自付膳食費新臺幣 1,460 元。",
        (Expected(MEAL, MATCH, (1460, 1460)),),
    ),
    Case(
        "F4",
        "Meals are not complimentary. Prices will be announced in March.",
        "伙食並非免費，將於 3 月公告價格。",
        (Expected(MEAL, UNCLEAR),),
    ),
    Case(
        "F5",
        "The meal fee is TWD 60 per day.",
        "伙食費每月新臺幣 1,800 元。",
        (Expected(MEAL, UNLIKE),),
    ),
    Case(
        "R1",
        "Two fixed rest days every week.",
        "每週固定休息 1 天。",
        (Expected(REST, DIFF, (2, 1)),),
    ),
    Case(
        "R2",
        "Line 6 workers get 4 regular days off per month.",
        "第 6 線員工每月固定休假 5 天。",
        (Expected(REST, DIFF, (4, 5)),),
    ),
    Case(
        "R3",
        "One scheduled day off each week.",
        "每星期固定放假一天。",
        (Expected(REST, MATCH, (1, 1)),),
    ),
    Case(
        "R4",
        "There are 2 regular rest days per week.",
        "每月固定休息 8 天。",
        (Expected(REST, UNLIKE),),
    ),
    Case(
        "R5",
        "Weekly rest days are not fixed. The roster is pending.",
        "每週休息天數未定，班表尚未公布。",
        (Expected(REST, UNCLEAR),),
    ),
    Case(
        "L1",
        "Paid annual leave is 12 days per year.",
        "每年享有帶薪特休 8 天。",
        (Expected(LEAVE, DIFF, (12, 8)),),
    ),
    Case(
        "L2",
        "Section 18. Employees receive 6 days of paid vacation each year.",
        "第 18 條。員工每年享有 9 天有薪特別休假。",
        (Expected(LEAVE, DIFF, (6, 9)),),
    ),
    Case(
        "L3",
        "Ten days of paid annual leave each year.",
        "每年有薪年假十天。",
        (Expected(LEAVE, MATCH, (10, 10)),),
    ),
    Case(
        "L4",
        "Paid annual leave: see the staff handbook (not supplied).",
        "帶薪特休日數詳見未提供的員工手冊。",
        (Expected(LEAVE, UNCLEAR),),
    ),
    Case(
        "L5",
        "The assembly department is on floor 7.",
        "組裝部門位於 7 樓。每年帶薪特休 11 天。",
        (Expected(LEAVE, ONE, one_side="C"),),
    ),
    # 交叉檢查主題與方向，契約條文順序刻意顛倒。
    Case(
        "M1",
        "Monthly meal fee: TWD 1,550.\nMonthly accommodation fee: TWD 2,250.",
        "住宿費每月新臺幣 1,550 元。\n伙食費每月新臺幣 2,250 元。",
        (Expected(MEAL, DIFF, (1550, 2250)), Expected(ROOM, DIFF, (2250, 1550))),
    ),
    Case(
        "M2",
        "Monthly base salary: TWD 37,450.\nFixed rest: 1 day per week.\nPaid annual leave: 14 days per year.",
        "每年帶薪特休 10 天。\n每月固定休息 5 天。\n每月基本薪資新臺幣 37,450 元。",
        (
            Expected(PAY, MATCH, (37450, 37450)),
            Expected(REST, UNLIKE),
            Expected(LEAVE, DIFF, (14, 10)),
        ),
    ),
    Case(
        "M3",
        "The monthly base salary is not TWD 35,500. The amount is undecided.\nMeal fee: TWD 72 per day.",
        "每月底薪並非新臺幣 35,500 元，金額尚未確定。",
        (Expected(PAY, UNCLEAR), Expected(MEAL, ONE, one_side="A")),
    ),
)


def correct_number(calc: Calculation, target: Expected) -> bool:
    """核對兩個數字及契約減招募的正負號，不能只看差額絕對值。"""
    if target.values is None:
        return False
    ad, contract = target.values
    currency = None if target.topic in (REST, LEAVE) else "TWD"
    try:
        return (
            calc.operation == "subtract"
            and calc.currency == currency
            and [Decimal(x) for x in calc.operands] == [contract, ad]
            and Decimal(calc.result) == contract - ad
        )
    except InvalidOperation:
        return False


def check_topic(target: Expected, rows: list[ComparisonUnit]) -> set[str]:
    """同主題的每一列都檢查，錯誤類別每個預期項只記一次。"""
    errors: set[str] = set()
    if not rows:
        errors.add("missing_row")
    if len(rows) > 1:
        errors.add("duplicate_row")
    if target.status == DIFF and not any(row.status == DIFF for row in rows):
        errors.add("major_missed")

    for row in rows:
        parts: list[ComparisonUnit | Segment] = [row, *row.segments]
        statuses = {part.status for part in parts}
        if statuses != {target.status}:
            errors.add("wrong_status")
        if target.status == DIFF and MATCH in statuses:
            errors.add("major_as_match")
        if target.status != DIFF and DIFF in statuses:
            errors.add("false_alarm")
        if target.values is None and MATCH in statuses:
            errors.add("unsafe_match")
        if target.one_side:
            sides = (bool(row.anchor_claim_id), bool(row.contract_claim_ids))
            if sides != (target.one_side == "A", target.one_side == "C"):
                errors.add("wrong_side")

        calculations = [
            part.calculation for part in parts if part.calculation is not None
        ]
        if target.values is None and calculations:
            errors.add("forbidden_calculation")
        elif target.status == DIFF and not calculations:
            errors.add("missing_delta")
        elif any(not correct_number(calc, target) for calc in calculations):
            errors.add("wrong_delta")
    return errors


def score(case: Case, response: CompareResponse | None) -> list[str]:
    errors: list[str] = []
    rows = response.units if response else []
    if response is None:
        errors.append("request_failed")
    else:
        if response.mode != "local" or response.direct_baseline is not None:
            errors.append("unexpected_mode")
        if response.subtotal is not None:
            errors.append("unexpected_subtotal")
        if Counter(row.status for row in rows) != Counter(response.summary_counts):
            errors.append("wrong_summary")
    expected = {item.topic: item for item in case.expected}
    for topic, target in expected.items():
        for error in sorted(check_topic(target, [r for r in rows if r.topic == topic])):
            errors.append(f"{error}:{topic}")
    for row in rows:
        if row.topic not in expected:
            errors.append(f"unexpected_row:{row.topic}")
    return errors


def report(responses: dict[str, CompareResponse | None]) -> dict[str, object]:
    """保留全分母。無回應也要計入漏報，輸出只列案例編號與錯誤類別。"""
    failures = {}
    counts: Counter[str] = Counter()
    for case in CASES:
        errors = score(case, responses.get(case.id))
        if errors:
            failures[case.id] = errors
            counts.update(error.split(":")[0] for error in errors)

    items = [target for case in CASES for target in case.expected]
    important = sum(item.status == DIFF for item in items)
    forbidden = sum(item.values is None for item in items)
    frozen = json.dumps([asdict(case) for case in CASES], sort_keys=True).encode()
    return {
        "reference": "AI-designed synthetic / AI-annotated / not human gold",
        "mode": "local",
        "cases_sha256": hashlib.sha256(frozen).hexdigest(),
        "rules_versions": sorted({r.rules_version for r in responses.values() if r}),
        "cases_passed": f"{len(CASES) - len(failures)}/{len(CASES)}",
        "expected_rows": len(items),
        "major_missed": f"{counts['major_missed']}/{important}",
        "major_as_match": f"{counts['major_as_match']}/{important}",
        "false_alarm": f"{counts['false_alarm']}/{len(items) - important}",
        "forbidden_calculation": f"{counts['forbidden_calculation']}/{forbidden}",
        "failures": failures,
    }


async def main() -> None:
    # 只有 CLI 載入應用程式。ASGI 直接在同一程序呼叫公開 API。
    from app.main import app

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    responses: dict[str, CompareResponse | None] = {}
    async with httpx.AsyncClient(
        transport=transport, base_url="http://localhost"
    ) as client:
        for case in CASES:
            try:
                result = await client.post(
                    "/api/v1/compare", json=case.request().model_dump(mode="json")
                )
                result.raise_for_status()
                responses[case.id] = CompareResponse.model_validate_json(result.content)
            except (httpx.HTTPError, ValueError):
                # 例外訊息可能含原文。失敗題留在分母內，繼續檢查下一題。
                responses[case.id] = None
    print(json.dumps(report(responses), indent=2))


if __name__ == "__main__":
    asyncio.run(main())
