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
    ORDINAL,
    RANGE_AMOUNT,
    free_in,
    money_mentions,
    normalized,
    ordinal_value,
    parse_count,
    parse_numeric_token,
    without_directives,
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
CLAUSE_BREAK = re.compile(r"[；;。！？!?]|\.(?=\s|$)")
CONDITION_ONLY = re.compile(
    r"^\s*(?:(?:甲方|乙方|所列|其|本條|僅|只|但|如|若|惟|以上|前述|上列)"
    r"|(?:the above|(?:this|it) applies|only |provided that|except |however|during |after |until |if |unless ))",
    re.I,
)
GROSS = re.compile(
    r"稅前|扣除前(?:金額)?|扣款前|未扣(?:除|款)前|\bgross\b|before (?:tax|deductions)|pre-tax",
    re.I,
)
NET = re.compile(
    r"稅後|到手|實領|\bnet (?:(?:monthly|base|basic) )*(?:pay|salary|income|earnings|wages?)\b"
    r"|(?<=\d) net\b|net of (?:tax|deductions)|after (?:tax|deductions)|post-tax|take-home pay",
    re.I,
)
INCL_OVERTIME = re.compile(
    r"含(?:有)?加班|加班費計入|includ(?:es?|ing) overtime|with overtime|overtime(?: pay)? (?:is )?included",
    re.I,
)
EXCL_OVERTIME = re.compile(
    r"不含加班|未含加班|加班(?:費)?另(?:行)?(?:計算|計付|計|支付)|excluding overtime"
    r"|overtime(?: pay)? (?:is )?(?:paid separately|excluded|not included)"
    r"|(?:does not include|not including|without(?: any)?|with no) overtime",
    re.I,
)
DEDUCTION = re.compile(
    r"(?:自|從|由).{0,8}(?:薪[資水]|工資).{0,5}(?:扣|減)|扣薪|deduct(?:ed|ion)? from (?:the |your )?(?:pay|salary|wages)"
    r"|\b(?:salary|wage|payroll) deduction\b",
    re.I,
)
SEPARATE = re.compile(
    r"另(?:行|外)?(?:支付|繳付|付|繳)|(?:paid|billed|collected|pay) separately|separate payment",
    re.I,
)
# 「不自薪資扣除」等否定扣薪敘述不能當成扣薪證據。
NEGATED_DEDUCTION = re.compile(
    r"(?:不|非|無[需須]|不會)(?:自|從|由)?(?:薪[資水]|工資)?(?:中)?(?:扣除|扣款|扣)"
    r"|(?:is |are |will )?not (?:be )?deducted from (?:the |your )?(?:pay|salary|wages)"
    r"|no (?:salary|wage|pay|payroll) deduction",
    re.I,
)


def without_negated_deduction(text: str) -> str:
    return NEGATED_DEDUCTION.sub(" ", text)


FULL_MONTH = re.compile(
    r"(?:整(?:一)?(?:個)?(?:曆)?|全|完整(?:工作|曆|受僱)?)月(?:份)?|足月"
    r"|\b(?:full|whole|complete) (?:working |calendar |employment )?months?\b",
    re.I,
)
FULL_TERM = re.compile(
    r"(?:全|整個|整段)(?:契約|合約)(?:期間)?|全期|(?:全部|整個)?僱(?:用|傭)期間"
    r"|\bthroughout (?:(?:the|your) )?(?:full |whole |entire )?(?:contract|employment|term)\b"
    r"|\b(?:entire|full|whole) (?:(?:contract|employment) (?:term|period)|term)\b"
    r"|\b(?:entire|whole) (?:contract|employment)\b|every service month",
    re.I,
)
NEGATED_APPLICABILITY = re.compile(
    rf"\b(?:not|never) (?:(?:applicable |valid |paid |charged )?for )?(?:a |the )?"
    rf"(?:{FULL_MONTH.pattern}|{FULL_TERM.pattern})"
    r"|(?:非|並非|不適用於)(?:全期|整(?:一)?曆?月|完整曆月)",
    re.I,
)
TERM_EXPIRY = re.compile(
    r"(?:至|到)(?:本)?(?:(?:契|合)約(?:期滿|終了)|約滿)|約滿為止"
    r"|\b(?:through(?: to)?|until) the end of (?:(?:the|your) )?(?:contract|employment term)\b",
    re.I,
)
PROBATION = re.compile(r"試用期|\bprobation(?:ary period)?\b|\btrial period\b", re.I)
AFTER_PROBATION = re.compile(
    r"試用期(?:滿|結束|屆滿)?後|after (?:the )?(?:probation(?:ary period)?|trial period)",
    re.I,
)
ATTENDANCE_REQUIRED = re.compile(
    r"全勤|(?<!不)(?<!無)(?:須|必須)(?:正常)?(?:出勤|到班)|\b(?:perfect|conditional on) attendance\b"
    r"|(?<!no )\battendance (?:is )?required\b",
    re.I,
)
ATTENDANCE = re.compile(
    rf"{ATTENDANCE_REQUIRED.pattern}|出勤|到班|上班日|\battendance\b"
    r"|\bon (?:each |any |the )?days? (?:actually )?(?:worked|attended|(?:you|they|workers?|employees?) work)\b"
    r"|\bon (?:a |the )day (?:you|they|(?:the )?(?:worker|employee)) works?\b",
    re.I,
)
OVERTIME_AVAILABILITY = re.compile(
    r"when overtime is available|if there is overtime|overtime is (?:not guaranteed|optional)|(?:optional|conditional) overtime"
    r"|有加班時|視加班|不保證提供加班|加班(?:並)?不保證|加班非固定",
    re.I,
)
OVERTIME_REFERENCE = re.compile(r"加班|\bovertime\b", re.I)
VARIABLE_AVAILABILITY = re.compile(
    r"不保證|視[^。；;\n]{1,35}而定|\bnot (?:always )?guaranteed\b"
    r"|\b(?:can(?:not|'t|’t)|could not) predict\b",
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
OPEN_PERIOD_LIMIT = re.compile(
    r"\bapplies (?:only )?(?:during|until|before)\b|\bonly (?:during|until)\b"
    r"|(?:僅|只)在[^。；;\n]{1,24}期間"
    r"|(?:本條|本項)[^。；;\n]{0,16}(?:適用至|適用到|截止於)",
    re.I,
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
ZH_SERVICE_MONTH = r"(?:個)?(?:服務|在職|受僱)?月"
EN_SERVICE_MONTH = r"(?:(?:service|employment) )?months?"
TERM_END = re.compile(
    rf"(?:前|首)\s*({RANGE_AMOUNT})\s*{ZH_SERVICE_MONTH}|(?:前|僅|只)首月"
    rf"|\b(?:first|initial)\s+({RANGE_AMOUNT})\s+{EN_SERVICE_MONTH}\b"
    rf"|\b(?:during|for|through) (?:the )?first {EN_SERVICE_MONTH}\b",
    re.I,
)
TERM_START = re.compile(
    rf"(?:第\s*({RANGE_AMOUNT})|首)\s*{ZH_SERVICE_MONTH}\s*(?:才開始|起|開始|以後|之後)"
    rf"|\b(?:from|starting(?: in| with)?)\s+(?:(?:the|your) )?(?:{EN_SERVICE_MONTH}\s+({RANGE_AMOUNT})(?!\w)"
    rf"|({ORDINAL})\s+{EN_SERVICE_MONTH}\b)"
    rf"|\b{EN_SERVICE_MONTH}\s+({RANGE_AMOUNT})\s+(?:onward|and thereafter)\b",
    re.I,
)
SERVICE_RANGES = (
    re.compile(
        rf"(?:第\s*({RANGE_AMOUNT})\s*(?:{ZH_SERVICE_MONTH})?|首月?)\s*(至|到|及|和|與|~|-|–)\s*第?\s*({RANGE_AMOUNT})\s*{ZH_SERVICE_MONTH}",
        re.I,
    ),
    re.compile(
        rf"\b{EN_SERVICE_MONTH}\s+({RANGE_AMOUNT})\s*(to|through|and|[-–])\s*({RANGE_AMOUNT})(?!\w)",
        re.I,
    ),
    re.compile(
        rf"\b({ORDINAL})(?:\s+{EN_SERVICE_MONTH}\b)?\s+(and|to|through)\s+(?:the )?({ORDINAL})\s+{EN_SERVICE_MONTH}\b",
        re.I,
    ),
)
SERVICE = re.compile(
    rf"(?:(?:連續)?(?:服務|任職|工作|受僱|做)\s*滿\s*({RANGE_AMOUNT})\s*((?:個)?月|年)(?:後)?"
    rf"|滿\s*({RANGE_AMOUNT})\s*(年)年資(?:後)?)"
    rf"|\bafter\s+({RANGE_AMOUNT}|an?)\s+(?:(?:full|complete[d]?)\s+)?(months?\b|years?\b)"
    r"(?!\s+(?:of\s+)?(?:the )?probation)(?:\s+(?:of\s+)?(?:continuous\s+)?(?:service|employment|work)\b)?",
    re.I,
)
SERVICE_ANNIVERSARY = re.compile(
    rf"\bafter (?:(?:the|your|their) )?({ORDINAL}) (?:(?:service|employment|work) anniversary\b"
    r"|anniversary of (?:service|employment|work)\b)",
    re.I,
)
FOLLOWING_MONTHS = re.compile(
    rf"[\s,]*(?:(?:for )?(?:the )?(?:next|following)\s+({RANGE_AMOUNT})\s+months?\b"
    rf"|(?:緊接|接下來|隨後|其後)(?:之|的)?\s*({RANGE_AMOUNT})\s*個?月(?:內)?)",
    re.I,
)
PROBATION_LENGTH = re.compile(
    rf"試用期\s*(?:為|長|共|[:：])?\s*({RANGE_AMOUNT})\s*個?月|({RANGE_AMOUNT})\s*[- ]months?\s+(?:long\s+)?probation(?:ary period)?"
    rf"|probation(?:ary)?(?: period)?\s+(?:is|of|lasts)\s+({RANGE_AMOUNT})\s+months?\b",
    re.I,
)
PROBATION_DEFINITION_SUFFIX = re.compile(
    rf"\s*(?:(?:即?為|是)|\b(?:is|are|constitute|make up) (?:the )?)\s*(?:{PROBATION.pattern})",
    re.I,
)
DURATION = re.compile(
    rf"(?:合約|契約)(?:期間|為期|期滿|期長)\s*(?:為|長|共|[:：])?\s*({RANGE_AMOUNT})\s*((?:個)?月|年)"
    rf"|(?:contract (?:duration|term)(?: is)?|contract for)\s*[:：]?\s*({RANGE_AMOUNT})\s+(months?\b|years?\b)",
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
    r"(?:由)?(?:勞工|受僱人|乙方).{0,5}(?:支付|負擔|承擔|另付)|自付|(?:the )?(?:worker|employee) (?:pays|shall pay|is responsible)"
    r"|(?:paid|payable|borne) (?:separately |directly )?by (?:the )?(?:worker|employee)",
    re.I,
)
EMPLOYER_PAYS = re.compile(
    r"(?:由)?(?:雇主|甲方).{0,5}(?:支付|負擔|承擔|另付)|(?:the )?(?:employer|company) (?:pays|shall pay|covers|is responsible)|covered by (?:the )?employer"
    r"|(?:paid|payable|borne) (?:separately |directly )?by (?:the )?(?:employer|company)",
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
    number = parse_numeric_token(normalized(token or "").strip())
    if not number or not number.isdigit():
        return None
    n = int(number) * (12 if unit in {"年", "year", "years"} else 1)
    return n if 1 <= n <= 1200 else None


def service_ranges(text: str) -> Iterable[tuple[int, int, int]]:
    """Yield inclusive service-month endpoints and the end offset of their wording."""
    for pattern in SERVICE_RANGES:
        for window in pattern.finditer(text):
            left, connector, right = window.groups()
            first = ordinal_value(left or "1") or month_value(left or "1")
            last = ordinal_value(right) or month_value(right)
            if first is None or last is None or not 1 <= first <= last <= 1200:
                continue
            if connector in {"and", "及", "和", "與"} and last != first + 1:
                continue
            yield first, last, window.end()


def conditions_in(text: str, topic: Topic) -> list[Condition]:
    items: list[Condition] = []
    applicability = NEGATED_APPLICABILITY.sub("", text)
    if FULL_TERM.search(applicability):
        items.append(Condition(kind="throughout_contract", value="true"))
    end = TERM_END.search(text)
    start = TERM_START.search(text)
    for first, last, _ in service_ranges(text):
        items.extend(
            [
                Condition(kind="service_month_start", value=str(first)),
                Condition(kind="service_month_end", value=str(last)),
            ]
        )
    if end and (value := month_value(first_group(end) or "1")) is not None:
        items.append(Condition(kind="service_month_end", value=str(value)))
    if start:
        token = first_group(start) or "1"
        if (
            value := ordinal_value(token) or month_value(token)
        ) is not None and value <= 1200:
            items.append(Condition(kind="service_month_start", value=str(value)))
    threshold = SERVICE.search(text)
    anniversary = SERVICE_ANNIVERSARY.search(text)
    months = None
    if threshold:
        token, unit = (part for part in threshold.groups() if part is not None)
        months = month_value("1" if token in {"a", "an"} else token, unit)
    elif anniversary and (years := ordinal_value(anniversary.group(1))) is not None:
        months = month_value(str(years), "year")
    if months is not None:
        items.append(Condition(kind="service_threshold", value=str(months)))
        milestone = threshold or anniversary
        if (
            milestone
            and (following := FOLLOWING_MONTHS.match(text, milestone.end()))
            and (length := month_value(first_group(following))) is not None
            and months + length <= 1200
        ):
            items.extend(
                [
                    Condition(kind="service_month_start", value=str(months + 1)),
                    Condition(kind="service_month_end", value=str(months + length)),
                ]
            )
    if PROBATION.search(text):
        if any(condition.kind == "service_month_end" for condition in items):
            pass
        elif lengths := probation_months(text):
            items.extend(
                Condition(kind="service_month_end", value=str(value))
                for value in sorted(lengths)
            )
        else:
            items.append(
                Condition(
                    kind="probation",
                    value="after" if AFTER_PROBATION.search(text) else "during",
                )
            )
    if FULL_MONTH.search(applicability):
        items.append(Condition(kind="full_month", value="true"))
    if ATTENDANCE.search(text):
        items.append(
            Condition(
                kind="attendance",
                value="required" if ATTENDANCE_REQUIRED.search(text) else "unspecified",
            )
        )
    if topic == Topic.INCOME and overtime_availability(text):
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
        applicability != text
        or NONLOCAL_EXCEPTION.search(text)
        or unsupported_dependency
        or OPEN_PERIOD_LIMIT.search(text)
        and not any(
            item.kind
            in {"service_month_start", "service_month_end", "probation", "attendance"}
            for item in items
        )
        or (topic == Topic.ANNUAL_LEAVE and UNPAID_LEAVE.search(text))
    ):
        items.append(Condition(kind="other", value="unspecified"))
    return list({(item.kind, item.value): item for item in items}.values())


def overtime_availability(text: str) -> bool:
    return bool(
        OVERTIME_AVAILABILITY.search(text)
        or OVERTIME_REFERENCE.search(text)
        and VARIABLE_AVAILABILITY.search(text)
    )


def probation_months(text: str) -> set[int]:
    return {
        value
        for match in PROBATION_LENGTH.finditer(text)
        if (value := month_value(first_group(match))) is not None
    } | {
        last
        for first, last, end in service_ranges(text)
        if first == 1 and PROBATION_DEFINITION_SUFFIX.match(text, end)
    }


def probation_definition(document: Document) -> tuple[int, list[Evidence]] | None:
    definitions: dict[int, list[Evidence]] = {}
    for paragraph in document.paragraphs:
        if paragraph.reading_status != "readable":
            continue
        for value in probation_months(normalized(without_directives(paragraph.text))):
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
            for match in DURATION.finditer(
                normalized(without_directives(paragraph.text))
            ):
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
    if category is None or NO_STATEMENT.search(text):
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
    trusted = without_directives(paragraph.text)
    start = 0
    for match in CLAUSE_BREAK.finditer(paragraph.text):
        if trusted[start : match.start()].strip():
            yield start, match.start()
        start = match.end()
    if trusted[start:].strip():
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
        r"(?:勞工|受僱人|乙方|雇主|甲方).{0,3}(?:不|無需|無須|不必)(?:支付|負擔|承擔)"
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
    # A note listing both collection methods without assigning a payer or
    # pointing to a specific clause is not a payment instruction.
    mixed_payment_note = (
        payer == "worker"
        and not contextual
        and DEDUCTION.search(without_negated_deduction(text))
        and SEPARATE.search(text)
        and re.search(r"記載|列示|說明|listed|described|recorded", text, re.I)
    )
    assigns_payment = not mixed_payment_note and (
        payer != "unspecified" or collection != "unspecified"
    )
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
