"""臺灣製造業同職缺合成文件對，AI 設計及標註，未經人工裁決。

在兩版 backend 下各執行 python -m eval.fresh_pairs，使用相同的
finals_probe 計分器與本機 ASGI 入口。只比較指定主題，不推算其他待遇。
"""

import asyncio
from unittest.mock import patch

from . import finals_probe as probe
from .finals_probe import (
    DIFF,
    LEAVE,
    MATCH,
    MEAL,
    ONE,
    PAY,
    REST,
    ROOM,
    UNCLEAR,
    UNLIKE,
    Case,
    Expected,
)

CASES = (
    Case(
        "FP01",
        "Press operator | Monthly base salary (before tax, excluding overtime): NT$34,650",
        "沖床操作員之稅前月基本薪資為新臺幣31,450元，不含加班費。",
        (Expected(PAY, DIFF, (34650, 31450)),),
    ),
    Case(
        "FP02",
        "The employer shall pay a gross basic wage of TWD 32600 per month, excluding overtime pay.",
        "雇主應按月給付稅前底薪新臺幣 32,600 元，加班費另計。",
        (Expected(PAY, MATCH, (32600, 32600)),),
    ),
    Case(
        "FP03",
        "Your gross monthly earnings may reach NT$46,800 including overtime.",
        "每月固定底薪為稅前新臺幣３３，０００元，不含加班費。",
        (Expected(PAY, UNLIKE),),
    ),
    Case(
        "FP04",
        "Assembly line | Basic pay per month, gross (no overtime included) | NTD 31850",
        "裝配線作業員：每月底薪（稅前、不含加班費）為新臺幣３５，８５０元。",
        (Expected(PAY, DIFF, (31850, 35850)),),
    ),
    Case(
        "FP05",
        "The factory pays a monthly base salary of TWD 32,750 before tax, exclusive of overtime pay.",
        "本廠按日給付稅前基本工資新臺幣1,520元，加班費另計。",
        (Expected(PAY, UNLIKE),),
    ),
    Case(
        "FP06",
        "We deduct NT$1,250 from your wages each month for the dormitory.",
        "雇主每月自勞工薪資扣收宿舍費新臺幣2,150元。",
        (Expected(ROOM, DIFF, (1250, 2150)),),
    ),
    Case(
        "FP07",
        "Accommodation fee | Monthly payroll deduction | TWD 1850",
        "住宿費：每月新臺幣１，８５０元，由薪資中扣除。",
        (Expected(ROOM, MATCH, (1850, 1850)),),
    ),
    Case(
        "FP08",
        "Workers pay the factory NT$2,400 a month for housing, separately from payroll.",
        "工廠提供工作服及安全鞋。工作地點為臺南廠。",
        (Expected(ROOM, ONE, one_side="A"),),
    ),
    Case(
        "FP09",
        "The worker shall pay the employer a separate monthly accommodation fee of NTD 2,750.",
        "勞工每月另行繳交住宿費新臺幣1,750元予雇主。",
        (Expected(ROOM, DIFF, (2750, 1750)),),
    ),
    Case(
        "FP10",
        "The monthly dormitory fee will be deducted from your salary. Amount to be determined.",
        "宿舍費每月從薪資扣除新臺幣1,380元。",
        (Expected(ROOM, UNCLEAR),),
    ),
    Case(
        "FP11",
        "Meals: NT$960 will be deducted from your pay every month.",
        "伙食費按月自薪資扣除，金額為新臺幣1,860元。",
        (Expected(MEAL, DIFF, (960, 1860)),),
    ),
    Case(
        "FP12",
        "Each worker pays the employer TWD 85 per day separately for meals.",
        "勞工每日另付雇主新臺幣85元作為伙食費。",
        (Expected(MEAL, MATCH, (85, 85)),),
    ),
    Case(
        "FP13",
        "Food processing plant. Duties include packing and labelling sealed cartons.",
        "工作內容為裝箱及貼標。每月伙食費新臺幣1,640元由薪資扣除。",
        (Expected(MEAL, ONE, one_side="C"),),
    ),
    Case(
        "FP14",
        "Meal fee (paid separately by the employee to the employer): NT$ 1,320 per month.",
        "勞工須每月另繳伙食費新臺幣２，０２０元給雇主。",
        (Expected(MEAL, DIFF, (1320, 2020)),),
    ),
    Case(
        "FP15",
        "Payroll deductions | Meals | TWD 420 per week",
        "薪資扣款項目｜伙食費｜每月新臺幣420元",
        (Expected(MEAL, UNLIKE),),
    ),
    Case(
        "FP16",
        "You have two fixed days off each week at the textile mill.",
        "紡織廠勞工每週固定休息一天。",
        (Expected(REST, DIFF, (2, 1)),),
    ),
    Case(
        "FP17",
        "Work schedule: 8 regular days off per month.",
        "排班規定：每月固定休假８天。",
        (Expected(REST, MATCH, (8, 8)),),
    ),
    Case(
        "FP18",
        "The employee shall have one regular day off every seven days.",
        "受僱人每月享有固定休息日四日。",
        (Expected(REST, UNLIKE),),
    ),
    Case(
        "FP19",
        "Regular days off | 10 days per month",
        "每月固定休息日為７日。",
        (Expected(REST, DIFF, (10, 7)),),
    ),
    Case(
        "FP20",
        "Factory operators get 2 regular days off every week.",
        "本廠作業員每週固定休息二日。",
        (Expected(REST, MATCH, (2, 2)),),
    ),
    Case(
        "FP21",
        "Paid annual leave in the second year of employment: 12 days.",
        "受僱第二年，勞工享有帶薪特別休假八日。",
        (Expected(LEAVE, DIFF, (12, 8)),),
    ),
    Case(
        "FP22",
        "In your third year of service you are entitled to 14 days of paid annual leave.",
        "服務年資第３年之有薪特別休假為１４天。",
        (Expected(LEAVE, MATCH, (14, 14)),),
    ),
    Case(
        "FP23",
        "Your paid annual leave entitlement for the first year of employment is still undecided.",
        "到職第一年之帶薪特休為六天。",
        (Expected(LEAVE, UNCLEAR),),
    ),
    Case(
        "FP24",
        "Paid annual leave | Fourth year of service | 20 days",
        "年資第四年：有薪特別休假15日。",
        (Expected(LEAVE, DIFF, (20, 15)),),
    ),
)


if __name__ == "__main__":
    # main 與 report 都從同一個模組取 CASES，僅在此獨立 CLI 暫時替換。
    with patch.object(probe, "CASES", CASES):
        asyncio.run(probe.main())
