"""AI 模擬與標註的虛構教材，非真人案例或人工裁決。

出題前曾看到 README 的歷史評測彙總，未看舊題、應用程式實作或本輪分數。
整合 finals_probe 後可從 backend 執行 python -m eval.transfer_pairs。
"""

import asyncio
from unittest.mock import patch

from eval import finals_probe as probe
from eval.finals_probe import (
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
        "T01",
        "On the packing line your base pay is NT$34,800 a month before tax. "
        "Overtime is extra.",
        "包裝線人員每月稅前底薪為新臺幣31,800元，加班費另計。",
        (Expected(PAY, DIFF, (34800, 31800)),),
    ),
    Case(
        "T02",
        "Dorm rent comes out of your pay each month. It'll be around NT$1,500.",
        "住宿費每月自薪資扣除新臺幣1,500元。",
        (Expected(ROOM, UNCLEAR),),
    ),
    Case(
        "T03",
        "Staff lunch plan | Flat payroll deduction: TWD 900/month",
        "員工午餐採包月制，每月固定扣薪新臺幣900元。",
        (Expected(MEAL, MATCH, (900, 900)),),
    ),
    Case(
        "T04",
        "The molding crew gets 10 scheduled days off every calendar month.",
        "成型組每曆月固定排休8天。",
        (Expected(REST, DIFF, (10, 8)),),
    ),
    Case(
        "T05",
        "After one full year at the plant, you get 9 days of paid annual leave "
        "for your second year.",
        "工作地點為本公司組裝廠。",
        (Expected(LEAVE, ONE, one_side="A"),),
    ),
    Case(
        "T06",
        "Shared dorm, per worker: TWD 1,200 deducted monthly from wages.",
        "合住宿舍按人收費，每人每月由工資代扣新臺幣2,400元。",
        (Expected(ROOM, DIFF, (1200, 2400)),),
    ),
    Case(
        "T07",
        "Base wage before tax, excluding OT: NT$205 per hour.",
        "正常工時之稅前月本薪為新臺幣33,000元，不含加班費。",
        (Expected(PAY, UNLIKE),),
    ),
    Case(
        "T08",
        "Paid annual leave in year 2 (1 year completed): 12 days",
        "受僱滿一年者，第二年享有給薪特別休假7日。",
        (Expected(LEAVE, DIFF, (12, 7)),),
    ),
    Case(
        "T09",
        "You'll have 2 days off each week, even on the rotating shift.",
        "輪班人員每週固定休假2日，依班表安排。",
        (Expected(REST, MATCH, (2, 2)),),
    ),
    Case(
        "T10",
        "We take NT$45 out of your wages for each lunch you order.",
        "午餐費每月固定自工資扣除新臺幣950元，不按用餐次數計費。",
        (Expected(MEAL, UNLIKE),),
    ),
    Case(
        "T11",
        "Your first 6 months of service earn you 3 days of paid annual leave "
        "to use before your first anniversary.",
        "到職滿六個月未滿一年期間，給予有薪特休3天。",
        (Expected(LEAVE, MATCH, (3, 3)),),
    ),
    Case(
        "T12",
        "For dinner at the plant, we'll deduct a flat NT$600 each month from your pay.",
        "廠內晚餐費採定額扣薪，每月新臺幣1,400元。",
        (Expected(MEAL, DIFF, (600, 1400)),),
    ),
    Case(
        "T13",
        "Position: electronics assembly operator. Day shift only.",
        "電子組裝員採固定日班，每月排休9日。",
        (Expected(REST, ONE, one_side="C"),),
    ),
    Case(
        "T14",
        "Monthly basic salary (before tax, no overtime included) | TWD 32,600",
        "每月本薪新臺幣35,600元，為稅前金額，未含加班工資。",
        (Expected(PAY, DIFF, (32600, 35600)),),
    ),
    Case(
        "T15",
        "If you live on site, the factory takes NT$1,750 a month from your pay for rent.",
        "入住廠區宿舍者，每月薪資代扣住宿費新臺幣1,750元。",
        (Expected(ROOM, MATCH, (1750, 1750)),),
    ),
    Case(
        "T16",
        "Shift schedule: 2 rostered days off per week.",
        "排班制度為每曆月排休8日。",
        (Expected(REST, UNLIKE),),
    ),
    Case(
        "T17",
        "You'll be working in the tool room at our Taichung plant.",
        "臺中廠工具室人員每月自薪資扣繳宿舍費新臺幣1,800元。",
        (Expected(ROOM, ONE, one_side="C"),),
    ),
    Case(
        "T18",
        "Once you've worked here for 2 full years, you get 15 paid annual leave "
        "days in your third year.",
        "服務年資滿二年後，第三年度之有薪特別休假為10日。",
        (Expected(LEAVE, DIFF, (15, 10)),),
    ),
    Case(
        "T19",
        "Monthly payroll deduction for canteen meals: TWD 1,100 to 1,600, "
        "depending on the menu.",
        "員工餐費按月自薪資扣取新臺幣1,300元。",
        (Expected(MEAL, UNCLEAR),),
    ),
    Case(
        "T20",
        "You'll start at NT$33,200 a month in base pay, before taxes. "
        "We pay overtime separately.",
        "起聘時每月底薪（稅前）為新臺幣33,200元，另給加班費。",
        (Expected(PAY, MATCH, (33200, 33200)),),
    ),
    Case(
        "T21",
        "In your second year, after 1 year of service, expect about 10 days "
        "of paid annual leave.",
        "年資滿一年之次年度享有有薪特別休假8日。",
        (Expected(LEAVE, UNCLEAR),),
    ),
    Case(
        "T22",
        "Housing deduction | Factory dorm | NT$2,800 per month from salary",
        "廠區宿舍租金由雇主按月從薪資中扣收，每月新臺幣1,600元。",
        (Expected(ROOM, DIFF, (2800, 1600)),),
    ),
    Case(
        "T23",
        "Your monthly base salary before tax will be set after the skills test. "
        "Overtime is paid on top.",
        "本職稅前底薪每月新臺幣32,000元，加班費外加。",
        (Expected(PAY, UNCLEAR),),
    ),
    Case(
        "T24",
        "Breakfast and lunch together: fixed monthly deduction from wages of NT$1,850.",
        "早、午兩餐合計每月固定自工資扣除新臺幣1,050元。",
        (Expected(MEAL, DIFF, (1850, 1050)),),
    ),
    Case(
        "T25",
        "You'll work a four-day week with 3 full days off every week.",
        "每週排定休息2整天，其餘為工作日。",
        (Expected(REST, DIFF, (3, 2)),),
    ),
)

if __name__ == "__main__":
    with patch.object(probe, "CASES", CASES):
        asyncio.run(probe.main())
