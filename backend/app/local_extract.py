import re
from collections.abc import Iterable
from typing import Literal

from .models import (
    Claim,
    CompareRequest,
    Condition,
    Document,
    Evidence,
    Extraction,
    Paragraph,
    Period,
    Quantity,
    Subtype,
    Topic,
    TopicReview,
)
from .text_rules import (
    COUNT_PATTERN,
    NUMBER_PATTERN,
    free_in,
    money_mentions,
    normalized,
    parse_count,
)

TOPIC_PATTERNS = (
    (
        Topic.ACCOMMODATION,
        Subtype.COMBINED,
        r"餐宿|食宿|board and lodging|room and board|meals? and (?:housing|lodging)",
    ),
    (
        Topic.ANNUAL_LEAVE,
        Subtype.LEAVE,
        r"特別休假|特休|年假|annual leave|paid vacation",
    ),
    (
        Topic.REGULAR_REST,
        Subtype.REST,
        r"休息日|例假|固定休息|週休|(?:日|天)休息|day[s]? off|(?:weekly|regular|rest) (?:rest|days?)",
    ),
    (
        Topic.ACCOMMODATION,
        Subtype.ACCOMMODATION,
        r"住宿|宿舍|房租|accommodation|dorm(?:itory)?|lodging|housing",
    ),
    (
        Topic.FOOD,
        Subtype.FOOD,
        r"伙食|膳食|餐費|餐飲|(?:meal|food)(?:s| fee| charge| allowance)?\b",
    ),
    (
        Topic.INCOME,
        Subtype.BASE_SALARY,
        r"基本(?:薪資|月薪|工資|薪|待遇)|底薪|\b(?:basic|base) (?:salary|pay|wage[s]?)\b",
    ),
    (
        Topic.INCOME,
        Subtype.TOTAL_EARNINGS,
        r"(?:月)?總(?:收入|所得|薪資)|total (?:gross |net |monthly )*(?:earnings|income|pay)|monthly total"
        r"|monthly (?:earnings|income) (?:may|can) (?:reach|be|exceed)",
    ),
    (Topic.INCOME, Subtype.BONUS, r"獎金|\bbonus(?:es)?\b"),
    (
        Topic.INCOME,
        Subtype.OVERTIME,
        r"加班(?:費|津貼)|\bovertime (?:pay|rate|compensation)\b",
    ),
    (
        Topic.INCOME,
        Subtype.UNKNOWN,
        r"薪[資水]|工資|日薪|時薪|月薪|\b(?:pay|salary|wages?)\b",
    ),
)
CLAUSE_BREAK = re.compile(r"[；;。！？]|\.(?=\s|$)")
UNTRUSTED_DIRECTIVE = re.compile(
    r"ignore (?:the |all |any )?(?:above|previous|prior|instructions?)|system prompt"
    r"|輸出(?:全部|一律)|忽略.{0,8}(?:上文|之前|以上|要求|規則|指令)",
    re.I,
)
CONDITION_ONLY = re.compile(
    r"^\s*(?:(?:甲方|乙方|所列|其|本條|僅|只|但|如|若|惟|以上|前述|上列)"
    r"|(?:the above|this applies|only |provided that|except |however|during |after |if |unless ))",
    re.I,
)
GROSS = re.compile(
    r"稅前|扣除前(?:金額)?|扣款前|未扣(?:除|款)前|\bgross\b|before (?:tax|deductions)|pre-tax",
    re.I,
)
NET = re.compile(
    r"稅後|到手|實領|\bnet (?:pay|salary|income|earnings)\b|after tax", re.I
)
INCL_OVERTIME = re.compile(r"含(?:有)?加班|including overtime|with overtime", re.I)
EXCL_OVERTIME = re.compile(
    r"不含加班|未含加班|加班(?:費)?另(?:行)?(?:計算|計付|計|支付)|excluding overtime|overtime (?:is )?paid separately",
    re.I,
)
DEDUCTION = re.compile(
    r"(?:自|從|由).{0,8}(?:薪[資水]|工資).{0,5}(?:扣|減)|扣薪|deduct(?:ed|ion)? from (?:the |your )?(?:pay|salary|wages)",
    re.I,
)
SEPARATE = re.compile(
    r"另行支付|另付|另外支付|paid separately|separate payment|pay separately", re.I
)
# 「不自薪資扣除」等否定扣薪敘述不能當成扣薪證據。
NEGATED_DEDUCTION = re.compile(
    r"(?:不|非|無[需須]|不會)(?:自|從|由)?(?:薪[資水]|工資)?(?:中)?(?:扣除|扣款|扣)"
    r"|(?:is |are |will )?not (?:be )?deducted from (?:the |your )?(?:pay|salary|wages)"
    r"|no (?:salary|wage|pay) deduction",
    re.I,
)


def without_negated_deduction(text: str) -> str:
    return NEGATED_DEDUCTION.sub(" ", text)


FULL_MONTH = re.compile(
    r"整月|全月|完整(?:工作)?月|足月|full (?:working )?month|complete month", re.I
)
FULL_TERM = re.compile(
    r"(?:全|整個|整段)(?:契約|合約)(?:期間)?|契約全期|合約全期|全期|(?:全部|整個)?僱(?:用|傭)期間|throughout (?:the )?(?:full |whole |entire )?(?:contract|employment)|entire (?:contract|term|employment)|(?:full|whole) contract (?:term|period)",
    re.I,
)
PROBATION = re.compile(r"試用期|\bprobation(?:ary period)?\b|\btrial period\b", re.I)
AFTER_PROBATION = re.compile(
    r"試用期(?:滿|結束|屆滿)?後|after (?:the )?(?:probation(?:ary period)?|trial period)",
    re.I,
)
ATTENDANCE = re.compile(r"全勤|依(?:實際)?出勤|attendance", re.I)
OVERTIME_AVAILABILITY = re.compile(
    r"when overtime is available|if there is overtime|overtime is not guaranteed"
    r"|有加班時|視加班|不保證提供加班|加班(?:並)?不保證",
    re.I,
)
GUARANTEED_MIN = re.compile(
    r"至少|不低於|\bat least\b|guaranteed minimum|no less than", re.I
)
POSSIBLE_MAX = re.compile(r"最高|最多|可達|\bup to\b|may (?:reach|earn)|maximum", re.I)
ESTIMATE = re.compile(
    r"(?:估計|約為|大約|約\s*(?=\d))|\b(?:estimated|approximately|around)\b", re.I
)
CONDITIONAL_FORMULA = re.compile(
    r"依.{0,18}(?:計算|計給)|(?:depending|based) on|according to", re.I
)
EXCEPTION = re.compile(r"僅|只限|但|例外|except|\bonly\b|however", re.I)
NONLOCAL_EXCEPTION = re.compile(
    r"但書|另有約定|特殊情況|例外|except(?:ion)?|unless|subject to", re.I
)
UNKNOWN_FEE = re.compile(
    r"不收取|免收|免付|免費|未定|不詳|另議|to be (?:agreed|determined)", re.I
)
PERIOD_PATTERNS: tuple[
    tuple[Literal["day", "week", "month", "year", "contract"], str], ...
] = (
    (
        "day",
        rf"每\s*({COUNT_PATTERN})?\s*(?:日|天)|\b(?:per|each|every)\s+(?:({COUNT_PATTERN})[\s-]+)?days?\b|\bdaily\b",
    ),
    (
        "week",
        rf"每\s*({COUNT_PATTERN})?\s*(?:週|周|星期)|\b(?:per|each|every)\s+(?:({COUNT_PATTERN})\s+)?weeks?\b|\bweekly\b",
    ),
    (
        "month",
        rf"每\s*({COUNT_PATTERN})?\s*(?:個)?月|每\s*一?\s*(?:個)?完整(?:工作)?月|完整工作月|月薪|\b(?:per|each|every)\s+(?:(?:full(?: working)?|complete)\s+)?(?:({COUNT_PATTERN})\s+)?months?\b|\bmonthly\b",
    ),
    (
        "year",
        rf"每\s*({COUNT_PATTERN})?\s*年|\b(?:per|each|every)\s+(?:({COUNT_PATTERN})\s+)?years?\b|\byearly\b",
    ),
)
TERM_END = re.compile(
    rf"(?:前\s*(?:({COUNT_PATTERN})\s*(?:個)?月|首月)|(?:first|initial)\s+(?:({COUNT_PATTERN})\s+months?|month\b)|僅首月"
    rf"|第\s*[1一]\s*(?:個)?月?\s*(?:至|到|~|～|-)\s*第?\s*({COUNT_PATTERN})\s*(?:個)?月"
    rf"|\bmonths?\s+1\s*(?:to|through|-|–)\s*({COUNT_PATTERN})\b)",
    re.I,
)
TERM_START = re.compile(
    rf"第\s*({COUNT_PATTERN})\s*(?:個)?月\s*(?:起|開始|以後|之後)|(?:from|starting(?: in| with)?)\s+(?:service\s+)?month\s+({COUNT_PATTERN})\b",
    re.I,
)
SERVICE = re.compile(
    rf"(?:連續)?(?:服務|任職|工作)\s*滿\s*({COUNT_PATTERN})\s*((?:個)?月|年)|after\s+({COUNT_PATTERN})\s+(months?|years?)(?:\s+(?:of\s+)?(?:continuous\s+)?(?:service|employment))?(?!\s+(?:of\s+)?probation)",
    re.I,
)
PROBATION_LENGTH = re.compile(
    rf"試用期\s*(?:為|長|共|[:：])?\s*({COUNT_PATTERN})\s*(?:個)?月|({COUNT_PATTERN})\s*[- ]months?\s+(?:long\s+)?probation(?:ary period)?"
    rf"|probation(?:ary period)?\s+(?:is|of|lasts)\s+({COUNT_PATTERN})\s+months?",
    re.I,
)
DURATION = re.compile(
    rf"(?:合約|契約)(?:期間|為期|期滿|期長)\s*(?:為|長|共|[:：])?\s*({COUNT_PATTERN})\s*((?:個)?月|年)|(?:contract (?:duration|term)(?: is)?|contract for)\s*[:：]?\s*({COUNT_PATTERN})\s+(months?|years?)",
    re.I,
)
DAY_AMOUNT = re.compile(
    rf"(?:有|為|享有|給予|提供|休息|休)\s*({COUNT_PATTERN})\s*(?:天|日)(?![週周期])"
    rf"|({COUNT_PATTERN})\s*(?:日|天)\s*(?:帶薪|特休|特別休假|年假|固定休息|休息日|例假|休息)"
    rf"|\b({COUNT_PATTERN})\s+(?:regular\s+)?days?(?:\s+of)?\s+(?:paid\s+annual leave|annual leave|off|rest)"
    rf"|\b({COUNT_PATTERN})\s+(?:fixed\s+|regular\s+|weekly\s+)?(?:rest\s+days?|days?\s+off)\b"
    rf"|\b({COUNT_PATTERN})\s+(?:paid\s+)?(?:annual\s+leave|leave|vacation)\s+days?\b"
    rf"|(?:annual leave|vacation)\s+(?:is|are|of)\s+({COUNT_PATTERN})\s+days?\b",
    re.I,
)
MONEY_BARE = re.compile(
    rf"(?<![a-z0-9_$.,+\-−])({NUMBER_PATTERN})\s*(?=元|塊|(?:per|a) (?:full )?month\b|$)",
    re.I,
)

RANGE = re.compile(
    rf"(?<![0-9,.])({NUMBER_PATTERN})\s*(?:[–—~～至到]|-\s*|to\s+)"
    rf"\s*(?:ntd|twd|nt\$|usd|us\$|新臺幣|eur|jpy|php)?\s*({NUMBER_PATTERN})(?![0-9,.])",
    re.IGNORECASE,
)
NO_STATEMENT = re.compile(
    r"(?:未(?:載明|提及|說明|記載)|不包含).{0,16}(?:條款|薪資|住宿|伙食|特休|休假)"
    r"|(?:does not|did not|do not) (?:state|specify|mention|list)"
    r"|\b(?:is|are) not (?:stated|specified|mentioned)\b"
    r"|\bno (?:meal charge|meal fee|accommodation fee|housing charge) is (?:stated|specified|mentioned)\b",
    re.IGNORECASE,
)
FEE_CONTEXT = re.compile(
    r"費|價|扣|收|付|負擔|免|free|charge|cost|fee|pay|deduct|covered", re.IGNORECASE
)

FEE_ALLOWANCE = re.compile(r"補助|津貼|補貼|\ballowance\b|\bsubsid(?:y|ized)\b", re.I)
UNPAID_LEAVE = re.compile(r"無薪|不支薪|不帶薪|不給薪|unpaid|without pay", re.I)
WORKER_PAYS = re.compile(
    r"(?:由)?(?:勞工|受僱人|乙方).{0,5}(?:支付|負擔|另付)|自付|(?:the )?(?:worker|employee) (?:pays|shall pay|is responsible)"
    r"|paid (?:separately |directly )?by (?:the )?(?:worker|employee)",
    re.I,
)
EMPLOYER_PAYS = re.compile(
    r"(?:由)?(?:雇主|甲方).{0,5}(?:支付|負擔|另付)|(?:the )?(?:employer|company) (?:pays|shall pay|covers|is responsible)|covered by (?:the )?employer"
    r"|paid (?:separately |directly )?by (?:the )?(?:employer|company)",
    re.I,
)
DEPENDENCY = re.compile(
    r"\bif\b|provided that|contingent on|subject to|unless|僅限|前提|條件是|(?:^|[，,])\s*(?:若|如|惟)",
    re.I,
)


def classification(text: str) -> tuple[Topic, Subtype] | None:
    for topic, subtype, pattern in TOPIC_PATTERNS:
        if re.search(pattern, text, re.I):
            if topic in {Topic.ACCOMMODATION, Topic.FOOD} and FEE_ALLOWANCE.search(
                text
            ):
                return topic, Subtype.UNKNOWN
            return topic, subtype
    return None


def period_in(text: str) -> Period:
    for unit, pattern in PERIOD_PATTERNS:
        match = re.search(pattern, text, re.I)
        if match:
            return Period(unit=unit, count=parse_count(first_group(match) or "1"))
    return Period(unit="contract", count="1") if FULL_TERM.search(text) else Period()


def periods_in(text: str) -> list[Period]:
    """Every explicitly worded period, for checking a model's choice among them."""
    found = [
        Period(unit=unit, count=parse_count(first_group(match) or "1"))
        for unit, pattern in PERIOD_PATTERNS
        for match in re.finditer(pattern, text, re.I)
    ]
    if FULL_TERM.search(text):
        found.append(Period(unit="contract", count="1"))
    return found


def first_group(match: re.Match[str]) -> str | None:
    return next((part for part in match.groups() if part), None)


def month_value(token: str | None, unit: str = "month") -> int | None:
    number = parse_count(token or "")
    if not number or not number.isdigit():
        return None
    n = int(number) * (12 if unit in {"年", "year", "years"} else 1)
    return n if 1 <= n <= 1200 else None


def conditions_in(text: str, topic: Topic) -> list[Condition]:
    items: list[Condition] = []
    if FULL_TERM.search(text):
        items.append(Condition(kind="throughout_contract", value="true"))
    end = TERM_END.search(text)
    start = TERM_START.search(text)
    if end and (value := month_value(first_group(end) or "1")) is not None:
        items.append(Condition(kind="service_month_end", value=str(value)))
    if start and (value := month_value(first_group(start))) is not None:
        items.append(Condition(kind="service_month_start", value=str(value)))
    threshold = SERVICE.search(text)
    if threshold:
        token, unit = (
            threshold.groups()[:2] if threshold.group(1) else threshold.groups()[2:]
        )
        if (months := month_value(token, unit)) is not None:
            items.append(Condition(kind="service_threshold", value=str(months)))
    if PROBATION.search(text):
        if any(condition.kind == "service_month_end" for condition in items):
            pass
        elif length := PROBATION_LENGTH.search(text):
            value = month_value(first_group(length))
            if value is not None:
                items.append(Condition(kind="service_month_end", value=str(value)))
        else:
            items.append(
                Condition(
                    kind="probation",
                    value="after" if AFTER_PROBATION.search(text) else "during",
                )
            )
    if topic == Topic.INCOME and FULL_MONTH.search(text):
        items.append(Condition(kind="full_month", value="true"))
    if ATTENDANCE.search(text):
        items.append(
            Condition(
                kind="attendance",
                value="required"
                if "全勤" in text or "perfect" in text
                else "unspecified",
            )
        )
    if topic == Topic.INCOME and OVERTIME_AVAILABILITY.search(text):
        items.append(Condition(kind="overtime_guarantee", value="not_guaranteed"))
    unsupported_dependency = DEPENDENCY.search(text) and not any(
        item.kind
        in {
            "service_month_start",
            "service_month_end",
            "attendance",
            "overtime_guarantee",
        }
        for item in items
    )
    if (
        NONLOCAL_EXCEPTION.search(text)
        or unsupported_dependency
        or (topic == Topic.ANNUAL_LEAVE and UNPAID_LEAVE.search(text))
    ):
        items.append(Condition(kind="other", value="unspecified"))
    return items


def probation_definition(document: Document) -> tuple[int, list[Evidence]] | None:
    definitions: dict[int, list[Evidence]] = {}
    for paragraph in document.paragraphs:
        if paragraph.reading_status != "readable":
            continue
        for match in PROBATION_LENGTH.finditer(normalized(paragraph.text)):
            value = month_value(first_group(match))
            if value is not None:
                definitions.setdefault(value, []).append(
                    Evidence(
                        document_id=document.id,
                        paragraph_id=paragraph.id,
                        start_char=0,
                        end_char=len(paragraph.text),
                        quote=paragraph.text,
                        supports=["conditions"],
                    )
                )
    return next(iter(definitions.items())) if len(definitions) == 1 else None


def contract_duration(documents: Iterable[Document]) -> int | None:
    values = set()
    for document in documents:
        for paragraph in document.paragraphs:
            if paragraph.reading_status != "readable":
                continue
            for match in DURATION.finditer(normalized(paragraph.text)):
                token, unit = (
                    match.groups()[:2] if match.group(1) else match.groups()[2:]
                )
                if (value := month_value(token, unit)) is not None:
                    values.add(value)
    return next(iter(values)) if len(values) == 1 else None


def quantity_in(text: str, topic: Topic) -> tuple[Quantity, str | None]:
    if topic in {Topic.REGULAR_REST, Topic.ANNUAL_LEAVE}:
        match = DAY_AMOUNT.search(text)
        amount = parse_count(first_group(match) or "") if match else None
        return Quantity(
            kind="exact", value=amount
        ) if amount is not None else Quantity(), None
    fees = topic in {Topic.ACCOMMODATION, Topic.FOOD}
    if fees and free_in(text):
        if not money_mentions(text) or all(
            amount == "0" for amount, _ in money_mentions(text)
        ):
            return Quantity(kind="exact", value="0"), None
        return Quantity(), None
    mentions = money_mentions(text)
    if bounds := RANGE.search(text):
        currency_set = {currency for _, currency in mentions}
        lower, upper = (parse_count(item) for item in bounds.groups())
        if lower is not None and upper is not None and len(currency_set) <= 1:
            return Quantity(
                kind="range",
                lower=lower,
                upper=upper,
                lower_inclusive=True,
                upper_inclusive=True,
            ), next(iter(currency_set), None)
        return Quantity(), None
    if len(mentions) > 1:
        return Quantity(), None
    match = MONEY_BARE.search(text)
    amount, currency = (
        mentions[0]
        if mentions
        else (parse_count(match.group(1)) if match else None, None)
    )
    if amount is None:
        if CONDITIONAL_FORMULA.search(text):
            return Quantity(kind="text", text="conditional"), None
        return Quantity(), None
    if GUARANTEED_MIN.search(text):
        return Quantity(kind="min", lower=amount, lower_inclusive=True), currency
    if POSSIBLE_MAX.search(text):
        return Quantity(kind="max", upper=amount, upper_inclusive=True), currency
    return Quantity(kind="exact", value=amount), currency


def make_claim(
    document: Document, paragraph: Paragraph, start: int, end: int, sequence: int
) -> Claim | None:
    quote = paragraph.text[start:end]
    text = normalized(quote)
    category = classification(text)
    if (
        category is None
        or UNTRUSTED_DIRECTIVE.search(text)
        or NO_STATEMENT.search(text)
    ):
        return None
    topic, subtype = category
    quantity, currency = quantity_in(text, topic)
    if (
        topic in {Topic.ACCOMMODATION, Topic.FOOD}
        and quantity.kind == "unknown"
        and not FEE_CONTEXT.search(text)
    ):
        return None
    if (
        subtype == Subtype.OVERTIME
        and quantity.kind == "unknown"
        and EXCL_OVERTIME.search(text)
    ):
        return None
    condition_only = quantity.kind == "unknown" and (
        bool(FULL_MONTH.search(text))
        and subtype == Subtype.UNKNOWN
        and paragraph.reading_status == "readable"
    )
    if condition_only:
        return None
    collection = (
        collection_in(text)
        if topic in {Topic.ACCOMMODATION, Topic.FOOD}
        else "unspecified"
    )
    basis: Literal["base", "total", "overtime", "bonus", "fee", "unknown"] = "unknown"
    if subtype == Subtype.BASE_SALARY:
        basis = "base"
    elif subtype == Subtype.TOTAL_EARNINGS:
        basis = "total"
    elif subtype == Subtype.OVERTIME:
        basis = "overtime"
    elif subtype == Subtype.BONUS:
        basis = "bonus"
    elif topic in {Topic.ACCOMMODATION, Topic.FOOD} and subtype != Subtype.UNKNOWN:
        basis = "fee"
    return Claim(
        claim_id=f"{paragraph.id}-{sequence}",
        document_id=document.id,
        topic=topic,
        subtype=subtype,
        quantity=quantity,
        currency=currency,
        unit="days" if topic in {Topic.REGULAR_REST, Topic.ANNUAL_LEAVE} else "money",
        period=period_in(text),
        pay_basis=basis,
        tax_basis="gross"
        if GROSS.search(text)
        else "net"
        if NET.search(text)
        else "unspecified",
        modality="guaranteed_min"
        if quantity.kind == "min"
        else "possible_max"
        if quantity.kind == "max"
        else "estimate"
        if ESTIMATE.search(text) or quantity.kind == "range"
        else "fixed"
        if quantity.kind == "exact"
        else "unknown",
        includes_overtime=False
        if EXCL_OVERTIME.search(text)
        else True
        if INCL_OVERTIME.search(text) or OVERTIME_AVAILABILITY.search(text)
        else None,
        payer=payer_in(text),
        collection_method=collection,
        conditions=conditions_in(text, topic),
        evidence_spans=[
            Evidence(
                document_id=document.id,
                paragraph_id=paragraph.id,
                start_char=start,
                end_char=end,
                quote=quote,
                supports=[
                    "topic",
                    "subtype",
                    "quantity",
                    "currency",
                    "unit",
                    "period",
                    "pay_basis",
                    "tax_basis",
                    "modality",
                    "includes_overtime",
                    "payer",
                    "collection_method",
                    "conditions",
                ],
            )
        ],
        reading_status=paragraph.reading_status,
        condition_review_status="reviewed_document_context",
    )


def spans(paragraph: Paragraph) -> Iterable[tuple[int, int]]:
    start = 0
    for match in CLAUSE_BREAK.finditer(paragraph.text):
        if start < match.start():
            yield start, match.start()
        start = match.end()
    if start < len(paragraph.text):
        yield start, len(paragraph.text)


def collection_in(
    text: str,
) -> Literal["salary_deduction", "separate_payment", "unspecified"]:
    if DEDUCTION.search(without_negated_deduction(text)):
        return "salary_deduction"
    if SEPARATE.search(text):
        return "separate_payment"
    return "unspecified"


def payer_signals(text: str) -> tuple[bool, bool]:
    text = re.sub(
        r"(?:勞工|受僱人|乙方|雇主|甲方).{0,3}(?:不|無需|無須)(?:支付|負擔)"
        r"|(?:worker|employee|employer|company) (?:shall not|does not|need not) pay",
        "",
        text,
        flags=re.I,
    )
    worker = bool(
        WORKER_PAYS.search(text) or DEDUCTION.search(without_negated_deduction(text))
    )
    return worker, bool(EMPLOYER_PAYS.search(text))


def payer_in(text: str) -> Literal["worker", "employer", "unspecified"]:
    worker, employer = payer_signals(text)
    if worker and not employer:
        return "worker"
    if employer and not worker:
        return "employer"
    return "unspecified"


def attach_context(
    claims: list[Claim],
    paragraph: Paragraph,
    start: int,
    end: int,
) -> None:
    quote = paragraph.text[start:end]
    text = normalized(quote).strip()
    if UNTRUSTED_DIRECTIVE.search(text):
        return
    index = int(paragraph.id[1:])
    preceding = [
        claim
        for claim in claims
        if (
            (source := claim.evidence_spans[0]).paragraph_id == paragraph.id
            and source.end_char <= start
        )
        or int(source.paragraph_id[1:]) == index - 1
    ]
    payer, collection = payer_in(text), collection_in(text)
    contextual = bool(
        CONDITION_ONLY.search(text) or EXCEPTION.search(text) or DEPENDENCY.search(text)
    )
    assigns_payment = payer != "unspecified" or collection != "unspecified"
    salary_statement = bool(
        FULL_MONTH.search(text)
        and re.search(r"所列工資|所有工資|工資由|all (?:pay|wages)", text)
    )
    targets = (
        [claim for claim in claims if claim.subtype == Subtype.BASE_SALARY]
        if salary_statement
        else preceding[-1:]
    )
    for claim in targets:
        extra = conditions_in(text, claim.topic)
        separate_overtime = claim.subtype == Subtype.BASE_SALARY and bool(
            EXCL_OVERTIME.search(text)
        )
        applies = (
            salary_statement
            or separate_overtime
            or (contextual and bool(extra))
            or (assigns_payment and claim.topic in {Topic.FOOD, Topic.ACCOMMODATION})
        )
        if not applies:
            continue
        if contextual and any(
            condition.kind in {"service_month_start", "service_month_end"}
            for condition in extra
        ):
            claim.conditions = [
                condition
                for condition in claim.conditions
                if condition.kind != "throughout_contract"
            ]
        claim.conditions = list(
            {(c.kind, c.value): c for c in [*claim.conditions, *extra]}.values()
        )
        supports = ["conditions"]
        if separate_overtime:
            if claim.includes_overtime is True:
                claim.condition_review_status = "pending_document_context"
            claim.includes_overtime = False
            supports.append("includes_overtime")
        if claim.topic in {Topic.FOOD, Topic.ACCOMMODATION}:
            if payer != "unspecified":
                if claim.payer not in {"unspecified", payer}:
                    claim.condition_review_status = "pending_document_context"
                claim.payer = payer
                supports.append("payer")
            if collection != "unspecified":
                if claim.collection_method not in {"unspecified", collection}:
                    claim.condition_review_status = "pending_document_context"
                claim.collection_method = collection
                supports.append("collection_method")
        claim.evidence_spans.append(
            Evidence(
                document_id=claim.document_id,
                paragraph_id=paragraph.id,
                start_char=start,
                end_char=end,
                quote=quote,
                supports=supports,
            )
        )
        if paragraph.reading_status != "readable":
            claim.reading_status = paragraph.reading_status


def extract_local(request: CompareRequest, documents: list[Document]) -> Extraction:
    claims: list[Claim] = []
    reviews: list[TopicReview] = []
    for document in documents:
        local: list[Claim] = []
        context_only: list[tuple[Paragraph, int, int]] = []
        for paragraph in document.paragraphs:
            for index, (start, end) in enumerate(spans(paragraph), 1):
                claim = make_claim(document, paragraph, start, end, index)
                if claim is not None:
                    local.append(claim)
                else:
                    context_only.append((paragraph, start, end))
        for paragraph, start, end in context_only:
            attach_context(local, paragraph, start, end)
        claims.extend(
            claim
            for claim in local
            if claim.topic in request.topics
            or (claim.subtype == Subtype.COMBINED and Topic.FOOD in request.topics)
        )
        for topic in request.topics:
            unassigned_unclear = any(
                paragraph.reading_status == "uncertain"
                and not any(
                    evidence.paragraph_id == paragraph.id
                    for claim in local
                    for evidence in claim.evidence_spans
                )
                for paragraph in document.paragraphs
            )
            reviews.append(
                TopicReview(
                    document_id=document.id,
                    topic=topic,
                    inspected_paragraph_ids=[
                        paragraph.id for paragraph in document.paragraphs
                    ],
                    reading_status="uncertain" if unassigned_unclear else "readable",
                )
            )
    if len(claims) > 100:
        for review in reviews:
            review.reading_status = "abstained"
    return Extraction(claims=claims[:100], reviews=reviews)
