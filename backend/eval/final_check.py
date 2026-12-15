"""臺灣製造業虛構職缺，AI 獨立出題與標註，未經人工裁決。

每對為同一職缺的完整短版招募與契約，僅核對指定主題。
數值依招募、契約排序，以新臺幣或天為單位。未填數值時禁止計算。
在 backend 目錄執行 python -m eval.final_check，沿用本機計分器。
"""

import asyncio
from unittest.mock import patch

from . import finals_probe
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
        "FC01",
        "Join our bicycle assembly line in Taichung. "
        "Your basic salary is NT$35,600 per month before tax.",
        "工作地點為臺中自行車組裝廠，稅前每月底薪為新臺幣 33,800 元。",
        (Expected(PAY, DIFF, (35600, 33800)),),
    ),
    Case(
        "FC02",
        "We need a label printer operator in Tainan. "
        "The monthly base pay before tax is TWD 32,450.",
        "臺南標籤印刷機操作員每月稅前基本薪資為新臺幣 32,450 元。",
        (Expected(PAY, MATCH, (32450, 32450)),),
    ),
    Case(
        "FC03",
        "For this job at the Hsinchu glass plant, "
        "your base salary after tax is NT$34,200 a month.",
        "新竹玻璃廠作業員之每月稅前底薪為新臺幣 36,500 元。",
        (Expected(PAY, UNLIKE),),
    ),
    Case(
        "FC04",
        "Can you read a parts drawing? Our lathe operators in Changhua "
        "get a fixed monthly base salary of NT$37,150 before tax.",
        "彰化廠車床操作員須能識讀零件圖。每月固定稅前底薪為新臺幣 38,400 元。",
        (Expected(PAY, DIFF, (37150, 38400)),),
    ),
    Case(
        "FC05",
        "Pack tea at our Nantou factory. "
        "We'll confirm your monthly base salary before tax at the interview.",
        "南投製茶廠包裝員每月稅前基本薪資為新臺幣 31,900 元。",
        (Expected(PAY, UNCLEAR),),
    ),
    Case(
        "FC06",
        "You'll work at our towel mill in Yunlin. "
        "We deduct NT$1,350 from your pay each month for the dormitory.",
        "雲林毛巾廠提供員工宿舍，每月住宿費新臺幣 1,350 元由薪資扣除。",
        (Expected(ROOM, MATCH, (1350, 1350)),),
    ),
    Case(
        "FC07",
        "The dorm is next to the Taoyuan cable factory. "
        "You pay the dormitory fee of NT$1,650 per month separately at the office.",
        "桃園電纜廠宿舍位於廠區旁。員工須每月向辦公室另繳住宿費新臺幣 2,100 元。",
        (Expected(ROOM, DIFF, (1650, 2100)),),
    ),
    Case(
        "FC08",
        "Sort tiles at our Miaoli ceramics plant. "
        "The factory deducts TWD 1,480 per month from your wages for housing.",
        "受僱人於苗栗陶瓷廠負責磁磚分級，報到時由領班指導作業流程。",
        (Expected(ROOM, ONE, one_side="A"),),
    ),
    Case(
        "FC09",
        "We have a room for you at the Kaohsiung valve plant. "
        "Your monthly dorm fee of NT$2,350 comes out of your paycheck.",
        "高雄閥門廠員工住宿費每月新臺幣 1,950 元，由雇主自薪資扣繳。",
        (Expected(ROOM, DIFF, (2350, 1950)),),
    ),
    Case(
        "FC10",
        "At our shoe factory in Taichung, you pay the dorm office "
        "a separate housing fee of NT$420 per week.",
        "臺中製鞋廠員工每月向宿舍辦公室另付住宿費新臺幣 1,680 元。",
        (Expected(ROOM, UNLIKE),),
    ),
    Case(
        "FC11",
        "Our Chiayi cannery serves lunch on workdays. "
        "We deduct a flat NT$850 a month from your wages for lunch.",
        "嘉義罐頭廠於工作日供應午餐，每月自員工薪資固定扣除午餐費新臺幣 1,120 元。",
        (Expected(MEAL, DIFF, (850, 1120)),),
    ),
    Case(
        "FC12",
        "Help us inspect circuit boards in New Taipei. "
        "Training takes place on the factory floor.",
        "新北電路板廠檢驗員於現場受訓。每月伙食費新臺幣 1,260 元由薪資扣除。",
        (Expected(MEAL, ONE, one_side="C"),),
    ),
    Case(
        "FC13",
        "You'll be packing noodles at our factory in Tainan. "
        "Pay the canteen separately for meals at a fixed NT$1,470 per month.",
        "臺南製麵廠包裝員每月須另向餐廳繳納固定伙食費新臺幣 1,470 元。",
        (Expected(MEAL, MATCH, (1470, 1470)),),
    ),
    Case(
        "FC14",
        "Our Taoyuan lens factory has a staff cafeteria. "
        "Your monthly meal fee is TWD 1,580, deducted from your salary.",
        "桃園鏡片廠設員工餐廳，每月伙食費由薪資扣除，金額尚未確定。",
        (Expected(MEAL, UNCLEAR),),
    ),
    Case(
        "FC15",
        "The Pingtung fruit processing plant offers a meal plan. "
        "If you sign up, we deduct NT$1,720 from your pay every month for meals.",
        "屏東水果加工廠員工如參加供餐方案，每月自薪資扣除伙食費新臺幣 1,390 元。",
        (Expected(MEAL, DIFF, (1720, 1390)),),
    ),
    Case(
        "FC16",
        "At our carton factory in Changhua, you get "
        "10 scheduled days off every calendar month.",
        "彰化紙箱廠每個曆月固定排休 8 天。",
        (Expected(REST, DIFF, (10, 8)),),
    ),
    Case(
        "FC17",
        "Join the quality team at our Keelung food factory. "
        "You have 2 regular days off per week.",
        "基隆食品廠品管人員每月固定休假 8 天。",
        (Expected(REST, UNLIKE),),
    ),
    Case(
        "FC18",
        "The Yilan paper mill is hiring machine operators. "
        "You will have 9 days off each month on a fixed roster.",
        "宜蘭紙廠機台操作員每月固定排休 9 日。",
        (Expected(REST, MATCH, (9, 9)),),
    ),
    Case(
        "FC19",
        "We make hand tools in Taichung. "
        "The number of regular days off per month has yet to be decided.",
        "臺中手工具廠員工每月固定休假 9 天。",
        (Expected(REST, UNCLEAR),),
    ),
    Case(
        "FC20",
        "You'll assemble fans at our Tainan plant. "
        "Each two-week shift cycle includes 4 scheduled days off.",
        "臺南電扇廠組裝員每兩週為一排班週期，每個週期固定休假 5 天。",
        (Expected(REST, DIFF, (4, 5)),),
    ),
    Case(
        "FC21",
        "Our Taoyuan textile mill gives you 12 days of paid annual leave "
        "when you complete 2 years of service.",
        "桃園紡織廠員工任職滿 2 年時享有帶薪特休 10 天。",
        (Expected(LEAVE, DIFF, (12, 10)),),
    ),
    Case(
        "FC22",
        "Work on the bottling line in Kaohsiung. "
        "After 6 months of service, you get 4 days of paid annual leave.",
        "高雄廠裝瓶線作業員到職滿 6 個月，享有 4 日有薪特別休假。",
        (Expected(LEAVE, MATCH, (4, 4)),),
    ),
    Case(
        "FC23",
        "In your second year at our Hsinchu sensor factory, "
        "you get 8 days of paid annual leave for that year.",
        "新竹感測器廠員工於任職第 3 年享有該年度有薪特休 11 天。",
        (Expected(LEAVE, UNLIKE),),
    ),
    Case(
        "FC24",
        "Join our furniture factory in Chiayi. "
        "You earn 15 days of paid annual leave on your third work anniversary.",
        "嘉義家具廠員工服務滿 3 年時，取得 17 天帶薪特別休假。",
        (Expected(LEAVE, DIFF, (15, 17)),),
    ),
    Case(
        "FC25",
        "Inspect zippers at our factory in New Taipei. "
        "You earn 9 days of paid annual leave after 1 year of service.",
        "新北拉鍊廠檢驗員負責成品外觀檢查，瑕疵品須分箱存放。",
        (Expected(LEAVE, ONE, one_side="A"),),
    ),
)


async def main() -> None:
    with patch.object(finals_probe, "CASES", CASES):
        await finals_probe.main()


if __name__ == "__main__":
    asyncio.run(main())
