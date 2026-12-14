"""臺灣製造業簽約核對教材。全為 AI 虛構與標註，無真實個案或人工裁決。

從 backend 執行 python -m eval.holdout_pairs。數值依招募、契約順序記錄。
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
        "H01",
        "You pay NT$900 a month for lunch at the plant.",
        "廠內午餐費由勞工每月負擔新臺幣1,650元。",
        (Expected(MEAL, DIFF, (900, 1650)),),
    ),
    Case(
        "H02",
        "In your second year here, you get 7 days of paid annual leave.",
        "到職第2年給予有薪特別休假7日。",
        (Expected(LEAVE, MATCH, (7, 7)),),
    ),
    Case(
        "H03",
        "Monthly base pay before tax (overtime excluded): NT$31,000 to NT$35,000, "
        "depending on experience.",
        "本薪每月新臺幣33,000元，為稅前金額，不含加班費。",
        (Expected(PAY, UNCLEAR),),
    ),
    Case(
        "H04",
        "The company bus stops at the main gate of the parts factory.",
        "員工宿舍收費標準：每人每月新臺幣1,200元。",
        (Expected(ROOM, ONE, one_side="C"),),
    ),
    Case(
        "H05",
        "The packing line has 2 guaranteed days off every week.",
        "包裝線人員每週固定休息1日。",
        (Expected(REST, DIFF, (2, 1)),),
    ),
    Case(
        "H06",
        "Paid annual leave in the second year of employment: 12 days.",
        "受僱滿1年未滿2年者，享有7日帶薪特休。",
        (Expected(LEAVE, DIFF, (12, 7)),),
    ),
    Case(
        "H07",
        "Your base salary is NT$36,500 a month before tax. Overtime is paid separately.",
        "乙方每月稅前底薪為新臺幣31,800元，加班費另計。",
        (Expected(PAY, DIFF, (36500, 31800)),),
    ),
    Case(
        "H08",
        "For dinner in the canteen, you pay NT$65 per meal.",
        "員工餐廳晚餐採包月制，每人每月收取新臺幣1,300元。",
        (Expected(MEAL, UNLIKE),),
    ),
    Case(
        "H09",
        "Dormitory rent per worker: NT$1,450/month.",
        "住宿員工按月繳交宿舍租金，每人新臺幣1,450元。",
        (Expected(ROOM, MATCH, (1450, 1450)),),
    ),
    Case(
        "H10",
        "Expect around 9 rest days a month, depending on orders.",
        "每月固定排休8日，由領班排定日期。",
        (Expected(REST, UNCLEAR),),
    ),
    Case(
        "H11",
        "Assembly operator — gross monthly base wage: NT$32,600, excluding overtime pay.",
        "組裝作業員底薪（稅前、不含加班費）：每月新臺幣32,600元。",
        (Expected(PAY, MATCH, (32600, 32600)),),
    ),
    Case(
        "H12",
        "Even on the night shift, you have 2 regular days off each week.",
        "夜班人員須於交班時填妥生產紀錄。",
        (Expected(REST, ONE, one_side="A"),),
    ),
    Case(
        "H13",
        "Once you finish your first year, you get 7 days of paid annual leave "
        "for the next year.",
        "年資滿2年未滿3年期間，勞工享有帶薪特別休假10日。",
        (Expected(LEAVE, UNLIKE),),
    ),
    Case(
        "H14",
        "Staff cafeteria | Lunch | Employee price: NT$90 per meal",
        "員工於廠內用午餐，每餐自付新臺幣50元。",
        (Expected(MEAL, DIFF, (90, 50)),),
    ),
    Case(
        "H15",
        "A bed in the shared dorm will cost you NT$800 each month.",
        "多人房住宿費按床位計收，每床每月新臺幣2,000元。",
        (Expected(ROOM, DIFF, (800, 2000)),),
    ),
    Case(
        "H16",
        "Shift schedule: 8 fixed days off per month.",
        "輪班人員每個月安排8天固定休息日。",
        (Expected(REST, MATCH, (8, 8)),),
    ),
    Case(
        "H17",
        "You only pay for nights you stay in the dorm, at NT$80 a night.",
        "宿舍採固定月租，每人每月新臺幣1,600元，不按入住天數調整。",
        (Expected(ROOM, UNLIKE),),
    ),
    Case(
        "H18",
        "For machine operators, the monthly basic salary before tax is NT$34,200. "
        "That leaves out overtime pay.",
        "機台操作員報到當日須參加廠內安全講習。",
        (Expected(PAY, ONE, one_side="A"),),
    ),
    Case(
        "H19",
        "You'll get paid annual leave in your third year. "
        "HR will confirm the number of days later.",
        "受僱第3年之有薪特休為10日。",
        (Expected(LEAVE, UNCLEAR),),
    ),
    Case(
        "H20",
        "The factory takes NT$1,850 out of your pay each month for meals.",
        "伙食費每月自薪資扣除新臺幣1,850元。",
        (Expected(MEAL, MATCH, (1850, 1850)),),
    ),
    Case(
        "H21",
        "Housing deduction for a four-person room: NT$2,400 per person per month.",
        "宿舍四人房每人每月從工資扣繳住宿費新臺幣1,100元。",
        (Expected(ROOM, DIFF, (2400, 1100)),),
    ),
    Case(
        "H22",
        "New hires on the inspection line receive two sets of uniforms.",
        "品檢線員工訂購廠內便當，每份自付新臺幣55元。",
        (Expected(MEAL, ONE, one_side="C"),),
    ),
    Case(
        "H23",
        "On our rotating roster, you get 8 scheduled days off each calendar month.",
        "輪班表以曆月為單位，每月固定排休10日。",
        (Expected(REST, DIFF, (8, 10)),),
    ),
    Case(
        "H24",
        "Base pay (monthly, before tax) — NT$30,750. Extra hours are paid on top.",
        "每月本薪新臺幣34,500元（稅前），延長工時工資不計入本薪。",
        (Expected(PAY, DIFF, (30750, 34500)),),
    ),
    Case(
        "H25",
        "After six months on the job, you have 3 days of paid annual leave "
        "for the rest of your first year.",
        "到職滿6個月至未滿1年期間，給予帶薪特別休假6日。",
        (Expected(LEAVE, DIFF, (3, 6)),),
    ),
)


if __name__ == "__main__":
    with patch.object(probe, "CASES", CASES):
        asyncio.run(probe.main())
