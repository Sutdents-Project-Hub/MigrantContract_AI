from .models import Segment, Status, Subtype, Topic

LABELS = {
    Subtype.BASE_SALARY: ("base pay", "基本薪資"),
    Subtype.TOTAL_EARNINGS: ("total earnings", "總收入"),
    Subtype.OVERTIME: ("overtime pay", "加班費"),
    Subtype.BONUS: ("bonuses", "獎金"),
    Subtype.ACCOMMODATION: ("accommodation charges", "住宿費"),
    Subtype.FOOD: ("meal charges", "伙食費"),
    Subtype.COMBINED: ("combined meals and accommodation", "合併餐宿費"),
    Subtype.REST: ("regular days off", "固定休息"),
    Subtype.LEAVE: ("paid annual leave", "帶薪特休"),
}
TOPICS = {
    Topic.INCOME: ("pay and earnings", "薪資與收入"),
    Topic.ACCOMMODATION: ("accommodation", "住宿"),
    Topic.FOOD: ("meals", "伙食"),
    Topic.REGULAR_REST: ("regular days off", "固定休息"),
    Topic.ANNUAL_LEAVE: ("paid annual leave", "帶薪特休"),
}
DETAILS = {
    "MATCH": (
        "The two statements agree on the basis shown below.",
        "兩份文字在下列適用條件與數值相符。",
    ),
    "QUANTITY_DIFF": (
        "The quantities differ on the same comparison basis.",
        "在相同的比較基礎下，兩邊數量不同。",
    ),
    "GUARANTEE_SHORTFALL": (
        "The contract value is below the stated guaranteed minimum.",
        "契約記載低於招募保證下限。",
    ),
    "FREE_VS_CHARGE": (
        "One statement specifies no charge and the other specifies a charge.",
        "一方明示免費，另一方載明收費。",
    ),
    "COLLECTION_METHOD_DIFF": (
        "One side deducts the charge from pay and the other calls for a separate payment.",
        "一方從薪資扣款，另一方要求另行支付。",
    ),
    "PAYER_DIFF": (
        "The two statements name different parties responsible for payment.",
        "兩份文件記載不同的費用負擔者。",
    ),
    "ONLY_ADVERTISEMENT": (
        "This item was found only in the recruitment text provided.",
        "僅在本次提供的招募文字找到本項記載。",
    ),
    "ONLY_CONTRACT": (
        "This item was found only in the contract text provided.",
        "僅在本次提供的契約文字找到本項記載。",
    ),
    "BOTH_NOT_STATED": (
        "No corresponding statement was found in the text provided.",
        "兩份提供的文字均未找到相應記載。",
    ),
    "SOURCE_INCOMPLETE": (
        "A missing page, attachment or referenced schedule may affect this item.",
        "缺頁、附件或引用附表可能影響本項。",
    ),
    "READING_UNCERTAIN": (
        "A relevant part of the source text is unclear.",
        "與本項有關的原文有無法辨讀的文字。",
    ),
    "VALUE_UNSPECIFIED": (
        "A value or a necessary comparison detail is missing.",
        "缺少數值或必要的比較資訊。",
    ),
    "EVIDENCE_INVALID": (
        "The citation or a key field could not be verified against its source.",
        "引文或關鍵欄位無法回到同一段原文核實。",
    ),
    "MODEL_ABSTAIN": (
        "The analysis could not reliably identify the relevant statement.",
        "本次無法可靠辨識相關記載。",
    ),
    "CONTEXT_UNVERIFIED": (
        "An exception or the context around the statement still needs review.",
        "仍須確認相關例外或上下文。",
    ),
    "CURRENCY_UNKNOWN_OR_MISMATCH": (
        "The currency is missing or differs between the two statements.",
        "幣別未標明或兩份文件使用不同幣別。",
    ),
    "PAY_BASIS_MISMATCH": (
        "The statements describe different types of earnings or costs.",
        "兩方描述不同的收入種類或費用項目。",
    ),
    "PERIOD_MISMATCH": (
        "The statements use different pay or rest cycles.",
        "兩方使用不同的給付或休息週期。",
    ),
    "UNIT_MISMATCH": ("The quantities use different units.", "兩方數量的單位不同。"),
    "TAX_BASIS_MISMATCH": (
        "The statements use different before-tax or after-tax bases.",
        "兩方稅前或稅後的比較基礎不同。",
    ),
    "MODALITY_MISMATCH": (
        "The statements have different levels of commitment, such as guaranteed versus possible amounts.",
        "兩方的承諾程度不同，例如保障金額與可能金額。",
    ),
    "CONDITION_MISMATCH": (
        "The statements apply under different or unclear eligibility conditions.",
        "兩方適用的出勤、年資、試用或其他條件有差異或未釐清。",
    ),
    "COVERAGE_GAP": (
        "The statements do not cover the same service months.",
        "兩份文字涵蓋的服務月份不同。",
    ),
    "AMBIGUOUS_ALIGNMENT": (
        "More than one potentially conflicting clause applies to this item.",
        "本項有多條可能適用且互有衝突的記載。",
    ),
    "COMBINED_FEE": (
        "The combined charge does not specify the cost of each item.",
        "合併費用沒有列出個別項目金額。",
    ),
}
QUESTIONS = {
    Subtype.BASE_SALARY: (
        "What is the agreed gross base pay for a full month, excluding overtime?",
        "整月工作、不含加班的稅前基本工資，最後約定多少？",
    ),
    Subtype.TOTAL_EARNINGS: (
        "How many overtime hours are needed to reach this amount? Is any amount guaranteed?",
        "達到這個總收入需要多少加班時數？有最低保障嗎？",
    ),
    Subtype.OVERTIME: (
        "How is overtime paid, and are any hours guaranteed?",
        "加班費如何計算？有保證加班時數嗎？",
    ),
    Subtype.ACCOMMODATION: (
        "What is the accommodation fee, who pays it, and during which months?",
        "住宿費是多少、由誰負擔、適用哪些月份？",
    ),
    Subtype.COMBINED: (
        "Can you list the meal and accommodation fees separately and explain how each is collected?",
        "可否分別列出餐費和住宿費，說明各自的收取方式？",
    ),
    Subtype.FOOD: (
        "Is the meal fee paid separately or deducted from pay, and was it disclosed at recruitment?",
        "伙食費是另付還是扣薪？招募時是否有書面說明？",
    ),
    Subtype.REST: (
        "How many regular days off are scheduled in each stated cycle?",
        "每個約定週期有幾天固定休息日？",
    ),
    Subtype.LEAVE: (
        "Can you provide a clear copy showing how many paid leave days apply at each service threshold?",
        "可否提供清晰版本，確認各年資門檻有幾天帶薪特休？",
    ),
}


# Only use the engine's reasons. Never interpolate source text into a takeaway.
FOLLOW_UP = {
    "SOURCE_INCOMPLETE": (
        "Can you provide the missing pages or attachments that apply to this item?",
        "可否補上這項約定相關的缺頁或附件？",
    ),
    "CURRENCY_UNKNOWN_OR_MISMATCH": (
        "Which currency applies? Could you write the currency code next to each amount?",
        "兩邊各用哪種幣別？可否在每個金額旁寫明幣別？",
    ),
    "TAX_BASIS_MISMATCH": (
        "Is each amount before or after tax? Can you show both on the same basis?",
        "兩個金額各是稅前還是稅後？能否用同一種方式列出？",
    ),
    "PERIOD_MISMATCH": (
        "What period does each figure cover? Can you show both for the same period?",
        "兩個數字各涵蓋多久？能否列出同一期間的數字？",
    ),
    "COLLECTION_METHOD_DIFF": (
        "Will this fee come out of my pay or do I pay it separately?",
        "這筆費用會從薪資扣除，還是要由我另外繳？",
    ),
    "PAYER_DIFF": (
        "Who pays this fee, the employer or me? Can you confirm that in writing?",
        "這筆費用由雇主還是由我負擔？能否寫進契約？",
    ),
    "FREE_VS_CHARGE": (
        "Is there a fee? If so, how much and who pays it?",
        "這項服務是否免費？若收費，金額是多少、由誰負擔？",
    ),
    "COMBINED_FEE": QUESTIONS[Subtype.COMBINED],
    "COVERAGE_GAP": (
        "Which terms apply during the remaining months of service?",
        "其餘服務月份適用哪些條件？",
    ),
}


def month_label(segment: Segment) -> tuple[str, str]:
    start, end = segment.start_month, segment.end_month
    if end is None:
        return f"From month {start}", f"從第 {start} 個月起"
    if end == start + 1:
        return f"In month {start}", f"第 {start} 個月"
    return f"In months {start}–{end - 1}", f"第 {start} 至 {end - 1} 個月"


def follow_up(
    subtype: Subtype, reasons: list[str], segments: list[Segment]
) -> list[tuple[str, str]]:
    if reasons == ["VALUE_UNSPECIFIED"] and subtype == Subtype.BASE_SALARY:
        return [
            (
                "What is the base pay, before or after tax, and what period does it cover?",
                "底薪是多少？是稅前還是稅後，按多久計算一次？",
            )
        ]
    if reasons == ["CONDITION_MISMATCH"] and subtype == Subtype.BASE_SALARY:
        return [
            (
                "What attendance or service requirements apply to this base pay? Does it require a full month of work?",
                "領這筆基本薪資需要哪些出勤或年資條件？是否必須工作滿整月？",
            )
        ]
    if reasons == ["QUANTITY_DIFF"] and subtype == Subtype.BASE_SALARY:
        return [
            (
                "The base pay figures differ. Which amount will be in my contract, and what is the gross base pay before overtime?",
                "兩邊基本薪資不同，契約以哪個金額為準？不含加班的稅前基本工資是多少？",
            )
        ]
    if reasons == ["QUANTITY_DIFF"] and subtype in (Subtype.LEAVE, Subtype.REST):
        en, zh = (
            (
                "How many days of paid annual leave will I receive for this length of service?",
                "這段年資可享幾天帶薪特休？能否在契約中確認？",
            )
            if subtype == Subtype.LEAVE
            else (
                "How many days off are guaranteed in each roster cycle?",
                "每個排班週期保證有幾天休息日？",
            )
        )
        verified = [s for s in segments if s.status == Status.COMPARABLE_DIFFERENCE]
        if len(verified) == 1 and (
            verified[0].start_month > 1 or verified[0].end_month is not None
        ):
            months_english, months_zh = month_label(verified[0])
            return [
                (f"{months_english}, {en[0].lower()}{en[1:]}", f"{months_zh}，{zh}")
            ]
        return [(en, zh)]
    questions = []
    for reason in reasons:
        if reason not in FOLLOW_UP:
            continue
        en, zh = FOLLOW_UP[reason]
        # Qualify only verified differences. A missing interval has no verified fee.
        periods = [
            month_label(s)
            for s in segments
            if s.status == Status.COMPARABLE_DIFFERENCE
            and reason in s.reason_codes
            and (s.start_month > 1 or s.end_month is not None)
        ]
        if len(periods) == 1:
            en = f"{periods[0][0]}, {en[0].lower()}{en[1:]}"
            zh = f"{periods[0][1]}，{zh}"
        questions.append((en, zh))
    return questions


def explain(
    topic: Topic,
    subtype: Subtype,
    status: Status,
    reasons: list[str],
    segments: list[Segment],
) -> tuple[str, str, list[str], list[str]]:
    known = [DETAILS[reason] for reason in reasons if reason in DETAILS]
    en = " ".join(item[0] for item in known)
    zh = "".join(item[1] for item in known)
    if status == Status.CONSISTENT:
        return en, zh, [], []
    en_label, zh_label = LABELS.get(subtype, TOPICS[topic])
    question_en, question_zh = QUESTIONS.get(
        subtype,
        (
            f"What are the written terms for {en_label}?",
            f"可否書面確認{zh_label}的約定？",
        ),
    )
    questions = follow_up(subtype, reasons, segments)
    if not questions or {"SOURCE_INCOMPLETE", "COVERAGE_GAP"} & set(reasons):
        questions.append((question_en, question_zh))
    pairs = list(dict.fromkeys(questions))
    return en, zh, [q[0] for q in pairs], [q[1] for q in pairs]
