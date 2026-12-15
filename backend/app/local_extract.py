import re
from collections.abc import Iterable
from typing import Literal

from .leave_table import HEADING, read_band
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
    NON_FEE_CONTEXT,
    NUMBER_PATTERN,
    ORDINAL,
    RANGE_AMOUNT,
    WORKER_WAIVER,
    free_in,
    money_mentions,
    monthly_installments,
    normalized,
    ordinal_value,
    parse_count,
    parse_numeric_token,
    without_directives,
)

LODGING = r"(?:accommodation|dorm(?:itory)?|lodging|housing|room)"
MEALS = r"(?:meals?|food|board)"
JOINED = r"\s*(?:and|&|\+|/)\s*"
ZH_LODGING = r"(?:住宿|宿舍|房租|房間)"
ZH_MEALS = r"(?:伙食|膳食|餐食|餐飲|膳費|餐資|用膳|餐券|供餐|餐款|晚餐|午餐|早餐|早點|早[、和及與]午(?:兩|二)?餐|午[、和及與]晚(?:兩|二)?餐)"
ZH_JOINED = r"(?:費)?(?:與|和|及|、|\+|/)"
TOPIC_PATTERNS = (
    (
        Topic.ACCOMMODATION,
        Subtype.COMBINED,
        rf"餐宿|食宿|膳宿|(?:費用|費用合計)涵蓋(?:床位|住宿)(?:與|及)(?:早晚餐|三餐|伙食)|{ZH_LODGING}{ZH_JOINED}{ZH_MEALS}|{ZH_MEALS}{ZH_JOINED}{ZH_LODGING}"
        rf"|\b(?:{LODGING}{JOINED}{MEALS}|{MEALS}{JOINED}{LODGING})\b",
    ),
    (
        Topic.ANNUAL_LEAVE,
        Subtype.LEAVE,
        r"特別休假|特休|年假|(?:有薪|帶薪)年休|annual[ -](?:paid )?leaves?\b|paid vacation|special leave in accordance with (?:the )?labor standards? act",
    ),
    (
        Topic.REGULAR_REST,
        Subtype.REST,
        r"\brest\s*[:|]|每(?:週|周|星期)(?:固定|保證|至少|安排|有|可)?休(?:假|息)?|"
        r"休息日|例假|排休(?=\s*[\d一二三四五六七八九十兩])|排定休息|固定排休|固定歇班|例行休息|固定(?:休息|休假|放假)|週休|(?:日|天)休(?:息|一|二|兩|\d)|固定休一整日|(?:輪期|週期|周期).{0,8}(?:休息|排休)|days? (?:off|of rest|away from work)|(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday) off|(?:weekly|regular|fixed|scheduled|rest) (?:rest|days?)",
    ),
    (
        Topic.ACCOMMODATION,
        Subtype.ACCOMMODATION,
        rf"{ZH_LODGING}|床位費|租金|staff residence|staff flat|staff room|bed space|bed charge|residence office|for the bed\b|\bbunk\b|accommodation|dorm(?:itory)?|lodging|housing|\brent(?:al fee)?\b",
    ),
    (
        Topic.FOOD,
        Subtype.FOOD,
        rf"{ZH_MEALS}|餐費|每餐|逐餐|\b(?:canteen|dinner|supper|breakfast|lunch)\b|(?:meal|food)(?:s| fee| charge| allowance)?\b",
    ),
    (
        Topic.INCOME,
        Subtype.BASE_SALARY,
        r"基本(?:薪資|月薪|工資|薪|待遇)|底薪|本薪|\b(?:basic|base) (?:monthly )?(?:salary|pay|wages?)\b|\b(?:gross|net) base (?:for|of|is|:)",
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
    r"稅前|扣除前(?:金額)?|扣款前|未扣(?:除|款)前|扣(?:除|繳)?稅款?前|\bgross\b"
    r"|(?:before|prior to) (?:any )?(?:tax(?:es)?|deductions|withholding)\b|pre[- ]tax\b",
    re.I,
)
NET = re.compile(
    r"稅後|到手|實領|\bnet (?:(?:monthly|base|basic) )*(?:pay|salary|income|earnings|wages?)\b"
    r"|(?<=\d) net\b|net of (?:tax|deductions)|after (?:any )?(?:tax|deductions|withholding)|post[- ]tax|take-home pay|扣(?:除|繳)?稅款?後",
    re.I,
)
INCL_OVERTIME = re.compile(
    r"含(?:有)?加班|加班費計入|includ(?:es?|ing) overtime|with overtime|overtime(?: pay)? (?:is )?included",
    re.I,
)
EXCL_OVERTIME = re.compile(
    r"不含加班|未含加班|加班(?:費)?另(?:行)?(?:計算|計付|計|支付)|另給加班費|(?:we |company )?pays? overtime separately|excluding ot\b|excluding overtime|exclusive of overtime|no overtime(?: pay)? (?:is )?included"
    r"|overtime(?: pay)? (?:is )?(?:paid separately|excluded|not included)"
    r"|(?:does not include|not including|without(?: any)?|with no) overtime",
    re.I,
)
DEDUCTION = re.compile(
    r"(?:自|從|由).{0,8}(?:薪[資水]|工資).{0,5}(?:扣|減)|扣薪|薪資代扣|\btakes? [^.;]{1,30} from your pay\b|deduct(?:ed|ion)? from (?:the |your )?(?:pay|salary|wages)"
    r"|\b(?:salary|wage|payroll) deduction\b|comes? (?:off|out of) (?:that month.s |your )?wages|從月薪代扣",
    re.I,
)
SEPARATE = re.compile(
    r"另(?:行|外)?(?:支付|繳付|付|繳)|(?:paid|billed|collected|pay) separately|separate payment|standalone payment|pay(?:s)? [^.;]{1,55} separately\b",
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


ZH_FULL_MONTH = r"(?:(?:完整|整|全)的?一?個?(?:工作|曆|受僱)?月(?:份)?|足月)"
EN_FULL_MONTH = (
    r"(?:full|whole|complete|entire)[ -](?:working |calendar |employment )?months?\b"
)
FULL_MONTH = re.compile(
    rf"{ZH_FULL_MONTH}|\b{EN_FULL_MONTH}"
    r"|\bcalendar month (?:worked|served) in full\b",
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
    rf"\b(?:not|never) (?:(?:applicable |valid |paid |charged )?(?:for|per|each|every) )?(?:a |the )?"
    rf"(?:{FULL_MONTH.pattern}|{FULL_TERM.pattern})"
    rf"|(?:非|不是|未滿|不足|不適用於)(?:全期|(?:一)?(?:個)?{ZH_FULL_MONTH})"
    r"|\b(?:partial|incomplete) (?:calendar )?months?\b|不足月|未滿月",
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
    r"全勤|(?:須|必須)(?:正常)?(?:出勤|到班)|\b(?:perfect|full|conditional on) attendance\b"
    r"|(?:所有|全部|每一?個?)(?:排定)?(?:工作日|班次)(?:均|都)?(?:出勤|到班)"
    r"|\b(?:work|attend)(?:s|ed|ing)? (?:all|every) (?:scheduled )?(?:workdays?|shifts?)\b"
    r"|(?<!no )\battendance (?:is )?required\b",
    re.I,
)
NEGATED_ATTENDANCE = re.compile(
    r"(?:不|無[須需]|毋須|未|非)(?:要求|限|必須|必|需|須)?(?:全勤|出勤|到班)"
    r"|\b(?:regardless of|without|no|not contingent on) (?:perfect |full )?attendance\b"
    r"|\battendance (?:is )?not required\b"
    r"|\bnot (?:required to )?(?:work|attend) (?:all|every)\b",
    re.I,
)
ATTENDANCE = re.compile(
    rf"{ATTENDANCE_REQUIRED.pattern}|出勤|到班|上班日|實際工作日|有上班|\battendance\b"
    r"|\b(?:workdays?|days? (?:actually )?(?:worked|on duty)|on duty|shifts? worked)\b"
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
POSSIBLE_MAX = re.compile(
    r"最高|最多|可達|上限|不得超過|不超過|\b(?:up to|not to exceed|no more than|capped at)\b|may (?:reach|earn)|maximum",
    re.I,
)
ESTIMATE = re.compile(
    rf"(?:估計|約為|大約|約略|左右|約\s*(?={RANGE_AMOUNT}|新臺幣|nt\$))|\b(?:estimated|approximately|around|roughly|circa)\b|\babout\s+(?={RANGE_AMOUNT}|nt\$|twd)",
    re.I,
)
CONDITIONAL_FORMULA = re.compile(
    r"依.{0,18}(?:計算|計給)|(?:depending|based) on|according to", re.I
)
EXCEPTION = re.compile(r"僅|只限|但|例外|except|\bonly\b|however", re.I)
NONLOCAL_EXCEPTION = re.compile(
    r"但書|另有約定|特殊情況|例外|除外|除非|不適用|另有規定|except(?:ion)?|unless|subject to|however",
    re.I,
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
# Discard only explicit denials before finding positive recurrence evidence.
NEGATED_PERIOD = re.compile(
    r"(?:並非|不是|未指定|未保證|不按)(?:為|以|按)?\s*(?:每|逐)[^,，。;；]*"
    r"|\bno (?:daily|weekly|monthly|annual|yearly) (?:conversion|equivalent|guarantee|minimum)\b"
    r"|\b(?:daily|weekly|monthly|annual|yearly) conversion is not (?:implied|specified|guaranteed)\b"
    r"|\bnot (?:specified |guaranteed |paid )?(?:(?:on an? |on a |on the )?(?:daily|weekly|monthly|annual|yearly)\b|(?:per|every|each)\s+[^,;.]+)",
    re.I,
)
DAY_CYCLE = (
    rf"(?:每\s*({COUNT_PATTERN})?\s*(?:日|天)"
    rf"|({COUNT_PATTERN})\s*(?:日|天)(?:為一|一)?(?:輪期|週期|周期|循環)"
    rf"|\b(?!(?:each|every) day (?:actually )?(?:worked|attended)\b)(?:per|each|every|(?<=rest days )within|(?<=days off )within)\s+(?:({COUNT_PATTERN})[\s-]+)?days?\b"
    rf"|\b({COUNT_PATTERN})[- ]day (?:roster |work |rest )?(?:cycle|period|rotation|block|window)\b|按日(?:給付|計薪|計算|支付)|日薪|\bdaily\b)"
)
PERIOD_PATTERNS: tuple[
    tuple[Literal["day", "week", "month", "year", "contract"], str], ...
] = (
    ("day", DAY_CYCLE),
    (
        "week",
        rf"每\s*({COUNT_PATTERN})?\s*(?:(?:週|周)(?!期)|星期)|週休|\b(?:per|each|every)\s+(?:({COUNT_PATTERN})\s+)?(?:roster |calendar )?weeks?\b|\bweekly\b|\b(?:days? off|rest days?|days? of rest) a week\b|/week\b",
    ),
    (
        "month",
        rf"每\s*({COUNT_PATTERN})?\s*個?\s*(?:曆?月|{ZH_FULL_MONTH})"
        rf"|(?:該月|當月)(?:由|向)|(?:按|以)(?:每)?(?:個)?(?:曆?月|{ZH_FULL_MONTH}(?!工作))|完整工作月|月薪|逐月|(?<![個\d一二三四五六七八九十])月(?:基本薪資|基本工資|底薪|本薪)"
        rf"|\b(?:per|each|every)\s+(?:({COUNT_PATTERN})\s+)?(?:{EN_FULL_MONTH}|(?:calendar )?months?\b)"
        rf"|\b(?:for )?(?:a|one) (?:{EN_FULL_MONTH}|calendar month\b)|\bmonthly\b|\beach of (?:your|the) first (?:[a-z-]+|\d+) (?:calendar )?months\b|(?:曆月|個月)對應之發薪各"
        r"|/\s*month\b|(?<=\d) a month\b|(?<=twd) a month\b|\bfor that month\b|\bthat month.s wages\b",
    ),
    (
        "year",
        rf"每\s*({COUNT_PATTERN})?\s*年|\b(?:per|each|every)\s+(?:({COUNT_PATTERN})\s+)?years?\b|\byearly\b|\bannually\b",
    ),
)
ZH_SERVICE_MONTH = r"個?(?:服務|在職|受僱|到職|入職|任職|工作|曆)?月"
EN_SERVICE_MONTH = r"(?:(?:service|employment|working|calendar) )?months?"
TERM_END = re.compile(
    rf"(?:前|首)\s*({RANGE_AMOUNT})\s*{ZH_SERVICE_MONTH}|(?:前|僅|只)首月"
    rf"|\b(?:first|initial)\s+({RANGE_AMOUNT})\s+{EN_SERVICE_MONTH}\b"
    rf"|\b(?:during|for|through) (?:the )?first {EN_SERVICE_MONTH}\b"
    rf"|\b(?:through|until) (?:the )?(?:end|completion) of (?:the )?({ORDINAL}) {EN_SERVICE_MONTH}\b"
    rf"|(?:截至|至|到)\s*第\s*({RANGE_AMOUNT})\s*{ZH_SERVICE_MONTH}(?:底|為止|結束|屆滿)",
    re.I,
)
TERM_START = re.compile(
    rf"(?:第\s*({RANGE_AMOUNT})|首)\s*{ZH_SERVICE_MONTH}\s*(?:才開始|起|開始)"
    rf"|\b(?:from|(?:starting|beginning)(?: in| with)?)\s+(?:(?:the|your) )?(?:{EN_SERVICE_MONTH}\s+({RANGE_AMOUNT})(?!\w)"
    rf"|({ORDINAL})\s+{EN_SERVICE_MONTH}\b)"
    rf"|\b{EN_SERVICE_MONTH}\s+({RANGE_AMOUNT})\s+(?:onwards?|and thereafter)\b"
    rf"|\b({ORDINAL}) {EN_SERVICE_MONTH}\s+(?:onwards?|and thereafter)\b",
    re.I,
)
SERVICE_RANGES = (
    re.compile(
        rf"(?:第\s*({RANGE_AMOUNT})\s*(?:{ZH_SERVICE_MONTH})?|首月?)\s*(至|到|及|和|與|~|-|–|、(?=第))\s*第?\s*({RANGE_AMOUNT})\s*{ZH_SERVICE_MONTH}",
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
    rf"(?:服務|任職|工作|受僱|年資|到職|入職|在職|做)\s*(?:已|達)?(?:滿|足|屆滿)\s*({RANGE_AMOUNT})\s*(個?月|年)(?:後)?"
    rf"|(?:滿|足)\s*({RANGE_AMOUNT})\s*(個?月|年)年資(?:後)?"
    rf"|\b({RANGE_AMOUNT}) (months?|years?) completed\b(?! (?:in|of|for|on))"
    rf"|\b(?:once|after) you(?:'ve| have) worked (?:here )?for ({RANGE_AMOUNT}) (?:full )?(months?|years?)\b(?! (?:in|of|for|on))"
    rf"|\b(?:at|upon|after) (?:the |your )?({RANGE_AMOUNT})[- ](month|year) (?:service|employment) mark\b"
    rf"|\b(?:once|after) (?:you|they) have ({RANGE_AMOUNT}) (?:continuous |consecutive )?(months?|years?) (?:on the job|of service|of employment)\b"
    rf"|\b(?:after|(?:on|upon) completion of|on completing|complet(?:ed|ing|es?))\s+({RANGE_AMOUNT}|an?)\s+(?:(?:full|complete[d]?)\s+)?(months?\b|years?\b)"
    r"(?!\s+(?:(?:the )?(?:probation|training|leave|trial|unpaid|study)|of (?!(?:continuous |uninterrupted )?(?:service|employment|work)\b)))"
    r"(?:\s+(?:of\s+)?(?:(?:continuous|uninterrupted)\s+)?(?:service|employment|work)\b)?",
    re.I,
)
YEAR_OF_SERVICE = re.compile(
    rf"(?:受僱|入職|到職|任職|服務|年資|工作)\s*第\s*({RANGE_AMOUNT})\s*年(?!屆滿(?:次日|翌日)起算)"
    rf"|第\s*({RANGE_AMOUNT})\s*個?(?:服務|受僱|任職|工作)年"
    rf"|\b({ORDINAL}) (?:year of (?:employment|service|work)|(?:service|employment) year)\b",
    re.I,
)
SERVICE_ANNIVERSARY = re.compile(
    rf"\b(?:after|on|upon|at) (?:(?:the|your|their) )?({ORDINAL}) (?:(?:service|employment|work) anniversary\b"
    r"|anniversary of (?:service|employment|work)\b)",
    re.I,
)
COMPLETED_MONTH = re.compile(
    rf"(?<!至)(?<!到)第\s*({RANGE_AMOUNT})\s*{ZH_SERVICE_MONTH}\s*(?:屆滿|期滿|結束|之後|以後)(?:後|時|之日)?"
    rf"|\b(?:after|(?:on|upon|at) completion of|at the end of|following|complet(?:e|ing|ed)|finish(?:ed)?) "
    rf"(?:(?:the|your|their) )?({ORDINAL}) {EN_SERVICE_MONTH}\b",
    re.I,
)
NEGATED_SERVICE = re.compile(
    r"(?:尚?未|不|未達)(?:屆)?滿|不足\s*(?:\d|[一二三四五六七八九十兩])"
    r"|\b(?:not (?:yet )?complet|before complet|fewer than|(?<!no )less than|not after)",
    re.I,
)
PARTIAL_TENURE = re.compile(
    rf"年\s*(?:半|又?\s*{RANGE_AMOUNT}\s*個?月)|個?月半"
    rf"|\byears?\s+(?:and\s+)?(?:a half|{RANGE_AMOUNT}\s+months?)\b",
    re.I,
)
FOLLOWING_MONTHS = re.compile(
    rf"[\s,]*(?:(?:for )?(?:the )?(?:next|following)\s+({RANGE_AMOUNT})\s+months?\b"
    rf"|(?:緊接|接下來|隨後|其後)(?:之|的)?\s*(?:({RANGE_AMOUNT})\s*個?月|(半年))(?:內)?"
    rf"|[^.;。；]{{0,90}}?\b(?:paid )?annual[ -]leave (?:to use )?(?:over|for|during) the "
    rf"(?:(?:next|following) ({RANGE_AMOUNT}) months?\b|({RANGE_AMOUNT}) months? that follow\b))",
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
    rf"(?:有|為|享有|給予|提供|排定|安排|保留|休息|休假|固定放假|休|特休|年假|特別休假|例假|休息日)\s*[:|]?\s*({COUNT_PATTERN})\s*(?:整)?(?:天|日)(?![週周輪期])"
    rf"|({COUNT_PATTERN})\s*(?:整)?(?:日|天)\s*(?:帶薪|有薪|特休|特別休假|年假|固定休息|休息日|例假|休息)"
    rf"|\b({COUNT_PATTERN})\s+(?:(?:fixed|regular|scheduled|rostered|whole|full|entire)\s+)?days?(?:\s+of)?\s+(?:paid\s+(?:annual[ -]leave|vacation)|annual leave|off|rest|away from work)"
    rf"|\brest(?: days?)?\s*[:|]\s*({COUNT_PATTERN})\s+days?\b"
    rf"|\b(?:rest days?|days? off)\s*[:|]\s*({COUNT_PATTERN})(?=\s+(?:per|each|every)\b|/week\b)"
    rf"|\b({COUNT_PATTERN})\s+(?:(?:fixed|regular|weekly|guaranteed|scheduled)\s+)?(?:rest\s+days?|days?\s+off)\b"
    rf"|\b({COUNT_PATTERN})\s+(?:paid\s+)?(?:annual\s+leave|leave|vacation)\s+days?\b"
    rf"|(?:annual leave|vacation)\s*(?:is|are|of|:)\s*({COUNT_PATTERN})\s+days?\b"
    r"|\b(a)\s+(?:fixed |regular )?(?:rest day|day off|day of rest)\b",
    re.I,
)
MONEY_BARE = re.compile(
    rf"(?<![a-z0-9_$.,+\-−])({NUMBER_PATTERN})\s*(?=元|塊|(?:per|a) (?:full )?month\b|$)",
    re.I,
)

RANGE = re.compile(
    rf"(?<![0-9,.])({NUMBER_PATTERN})\s*(?:[–—~～至到]|-\s*|to\s+)"
    rf"\s*(?:ntd|twd|nt\$|usd|us\$|新臺幣|eur|jpy|php)?\s*({NUMBER_PATTERN})(?![0-9]|[.,/]\d)",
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
    r"費|價|扣|收|付|負擔|餐資|餐款|分擔|免|房租|租金|free|charge|cost|fee|pay|deduct|covered|waived|comes off|comes out of|\brent\b",
    re.IGNORECASE,
)

FEE_ALLOWANCE = re.compile(r"補助|津貼|補貼|\ballowance\b|\bsubsid\w*\b", re.I)
UNPAID_LEAVE = re.compile(r"無薪|不支薪|不帶薪|不給薪|unpaid|without pay", re.I)
ZH_WORKER = r"(?:勞工|受僱人|乙方|員工|移工|工人|住宿者|使用者本人|本人)"
ZH_EMPLOYER = r"(?:雇主|甲方|公司|工廠|工場)"
EN_WORKER = r"(?:worker|employee)s?"
EN_EMPLOYER = r"(?:employer|company|mill|factory)"
EN_RESIDENT = rf"{EN_WORKER} who (?:use|live in|stay in) (?:the |a )?(?:staff |company )?dorm(?:itory)?"
RESIDENT = re.compile(
    rf"(?:入住|使用)(?:廠區|公司|員工)?宿舍者|住宿者|\b(?:{EN_RESIDENT}|residents?)\b",
    re.I,
)


def payment_pattern(zh: str, en: str) -> re.Pattern[str]:
    return re.compile(
        rf"{zh}\s*(?:也|亦)?(?:須|需|應|負責)?(?:每日|每週|每月|每餐)?(?:自行|另行|直接|全額|另)?(?:向房東)?(?:支付|負擔|承擔|分擔|繳付|給付|付清|交付|付|繳)"
        rf"|\b{en} (?:shall |will |must )?(?:directly |separately |fully )?(?:pays?|covers?|bears?|is responsible)\b"
        rf"|\bcosts? (?:the |each )?{en}\s+(?=(?:nt\$|twd|ntd|usd|\d))"
        rf"|\b(?:paid|payable|borne|covered) (?:separately |directly |in full )?(?:to (?:the )?landlord )?by (?:the )?{en}\b",
        re.I,
    )


WORKER_PAYS = payment_pattern(ZH_WORKER, rf"(?:{EN_WORKER}|{EN_RESIDENT}|residents?)")
EMPLOYER_PAYS = payment_pattern(ZH_EMPLOYER, EN_EMPLOYER)
DEPENDENCY = re.compile(
    r"\bif\b|provided that|contingent on|subject to|unless|僅限|前提|條件是|(?:^|[，,])\s*(?:若|如|惟)",
    re.I,
)


def has_fee_allowance(text: str) -> bool:
    return bool(FEE_ALLOWANCE.search(NON_FEE_CONTEXT.sub(" ", text)))


def classification(text: str) -> tuple[Topic, Subtype] | None:
    for topic, subtype, pattern in TOPIC_PATTERNS:
        if re.search(pattern, text, re.I):
            if topic in {Topic.ACCOMMODATION, Topic.FOOD} and has_fee_allowance(text):
                return topic, Subtype.UNKNOWN
            return topic, subtype
    return None


def period_in(text: str) -> Period:
    text = NEGATED_PERIOD.sub("", text)
    for unit, pattern in PERIOD_PATTERNS:
        match = re.search(pattern, text, re.I)
        if match:
            return Period(
                unit=unit, count=parse_numeric_token(first_group(match) or "1")
            )
    if re.search(
        r"\bannual[ -](?:paid )?leaves?\b|特別休假|特休|年假", text, re.I
    ) and not UNPAID_LEAVE.search(text):
        return Period(unit="year", count="1")
    return Period(unit="contract", count="1") if FULL_TERM.search(text) else Period()


def periods_in(text: str) -> list[Period]:
    """Every explicitly worded period, for checking a model's choice among them."""
    text = NEGATED_PERIOD.sub("", text)
    found = [
        Period(unit=unit, count=parse_numeric_token(first_group(match) or "1"))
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
            if connector in {"and", "及", "和", "與", "、"} and last != first + 1:
                continue
            yield first, last, window.end()


def service_conditions(text: str, topic: Topic) -> Iterable[Condition]:
    """Completion is a threshold for leave. A fee after month N starts at N+1."""
    if topic == Topic.ANNUAL_LEAVE:
        following = re.search(
            rf"(?:任職|到職|服務)(?:首|第({RANGE_AMOUNT}))年屆滿(?:次日|翌日)起算({RANGE_AMOUNT})個月",
            text,
        )
        if following and not NEGATED_SERVICE.search(text):
            completed = month_value(following[1] or "1", "year")
            duration = month_value(following[2])
            if completed and duration and completed + duration <= 1200:
                yield Condition(kind="service_threshold", value=str(completed))
                yield Condition(
                    kind="service_month_end", value=str(completed + duration)
                )
                yield Condition(kind="service_month_start", value=str(completed + 1))
    if NEGATED_SERVICE.search(text):
        return
    if PARTIAL_TENURE.search(text):
        yield Condition(kind="other", value="unspecified")
        return
    if topic == Topic.ANNUAL_LEAVE and (year := YEAR_OF_SERVICE.search(text)):
        token = first_group(year) or ""
        n = ordinal_value(token) or month_value(token)
        if (
            not n
            or n > 100
            or len(YEAR_OF_SERVICE.findall(text)) != 1
            or re.match(
                r"度?\s*(?:以上|屆滿|後|起|未滿|至|以前|開始|及|和|上半年|下半年)",
                text[year.end() :],
            )
            or re.search(
                r"\b(?:after|from|before|until|through|since|completing|end of|onwards?|half)\b|自(?:入職|到職|任職|年資|工作)|屆滿|以後",
                text,
            )
        ):
            yield Condition(kind="other", value="unspecified")
        else:
            yield Condition(kind="service_month_start", value=str((n - 1) * 12 + 1))
            yield Condition(kind="service_month_end", value=str(n * 12))
    for pattern in (SERVICE, SERVICE_ANNIVERSARY, COMPLETED_MONTH):
        for milestone in pattern.finditer(text):
            if pattern is SERVICE:
                token, unit = (part for part in milestone.groups() if part is not None)
                months = month_value("1" if token in {"a", "an"} else token, unit)
            else:
                token = first_group(milestone) or ""
                number = ordinal_value(token) or month_value(token)
                months = month_value(
                    str(number), "year" if pattern is SERVICE_ANNIVERSARY else "month"
                )
            if months is None:
                yield Condition(kind="other", value="unspecified")
                continue
            following = FOLLOWING_MONTHS.match(text, milestone.end())
            starts_phase = topic in {Topic.FOOD, Topic.ACCOMMODATION} or (
                topic != Topic.ANNUAL_LEAVE and pattern is COMPLETED_MONTH
            )
            if following or not starts_phase:
                yield Condition(kind="service_threshold", value=str(months))
            if following:
                length = (
                    6
                    if first_group(following) == "半年"
                    else month_value(first_group(following))
                )
                if length is None or months + length > 1200:
                    yield Condition(kind="other", value="unspecified")
                    continue
                yield Condition(kind="service_month_end", value=str(months + length))
            elif not starts_phase:
                continue
            if months < 1200:
                yield Condition(kind="service_month_start", value=str(months + 1))
            else:
                yield Condition(kind="other", value="unspecified")


def leave_window(text: str) -> tuple[int, int] | None:
    """Return (completed months, duration) only for one explicit, adjacent window."""
    parts = list(service_conditions(text, Topic.ANNUAL_LEAVE))
    if [p.kind for p in parts] != [
        "service_threshold",
        "service_month_end",
        "service_month_start",
    ]:
        return None
    threshold, end, start = (int(p.value) for p in parts)
    if start == threshold + 1 and end >= start:
        return threshold, end - threshold
    return None


def conditions_in(text: str, topic: Topic) -> list[Condition]:
    if topic == Topic.ANNUAL_LEAVE and (band := read_band(text)):
        return band.limits()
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
    for boundary in (start, end):
        if not boundary:
            continue
        token = first_group(boundary) or "1"
        value = ordinal_value(token) or month_value(token)
        if not value or value > 1200:
            items.append(Condition(kind="other", value="unspecified"))
        else:
            items.append(
                Condition(
                    kind="service_month_start"
                    if boundary is start
                    else "service_month_end",
                    value=str(value),
                )
            )
    items.extend(service_conditions(text, topic))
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
    if FULL_MONTH.search(SERVICE.sub(" ", applicability)):
        items.append(Condition(kind="full_month", value="true"))
    # Working the full month is distinct from perfect attendance or a
    # minimum number of shifts. Do not count 出勤 twice in the first case.
    attendance_text = (
        re.sub(rf"{ZH_FULL_MONTH}出勤", "", text) if topic == Topic.INCOME else text
    )
    if ATTENDANCE.search(attendance_text):
        items.append(
            Condition(
                kind="attendance",
                value="required"
                if ATTENDANCE_REQUIRED.search(text)
                and not NEGATED_ATTENDANCE.search(text)
                else "unspecified",
            )
        )
    if topic == Topic.INCOME and overtime_availability(text):
        items.append(Condition(kind="overtime_guarantee", value="not_guaranteed"))
    if topic == Topic.ACCOMMODATION and RESIDENT.search(text):
        items.append(Condition(kind="other", value="unspecified"))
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
        or NEGATED_SERVICE.search(text)
        or (
            topic in {Topic.ACCOMMODATION, Topic.FOOD}
            and re.search(
                r"分別計|各收|各為|各自計|每項|per item|priced separately|charged individually|(?:\d|twd) each (?:per |a )month\b",
                text,
                re.I,
            )
        )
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


def day_amounts(text: str) -> set[str]:
    if band := read_band(text):
        return {band.days}
    # In 每七日休息一日, 七日 is a denominator, never a day off.
    without_cycle = re.sub(DAY_CYCLE, " ", text, flags=re.I)
    # A single explicitly named, full weekly day off is one day. Avoid
    # inferring a quantity for a list of weekdays or part of a day.
    weekdays = re.findall(
        r"星期[一二三四五六日天]|週[一二三四五六日天]|\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
        text,
        re.I,
    )
    if (
        len(weekdays) == 1
        and re.search(r"(?:day off in full every week|為每週之完整休息日)", text, re.I)
        and not re.search(r"不|未|not |except|half|only|\d| and |或|及|、", text)
    ):
        return {"1"}
    amounts = set()
    if re.search(r"annual[ -](?:paid )?leave|rest days?|days? off", text, re.I):
        # A form's right-hand value is distinct from a cycle length.
        field = re.search(
            rf"[:|]\s*({COUNT_PATTERN})\s+days?(?:\s+(?:per|each|every)\s+(?:week|month|year))?\s*[.]?$",
            text,
            re.I,
        )
        if field and (value := parse_numeric_token(normalized(field[1]))) is not None:
            amounts.add(value)
    for found in re.finditer(
        rf"應有\s*({COUNT_PATTERN})\s*(?:日|天)?之休息", without_cycle
    ):
        if (n := parse_numeric_token(found[1])) is not None:
            amounts.add(n)
    for match in DAY_AMOUNT.finditer(without_cycle):
        token = first_group(match) or ""
        value = "1" if token.lower() == "a" else parse_numeric_token(normalized(token))
        if value is not None:
            amounts.add(value)
    return amounts


def without_attendance_minimum(text: str) -> str:
    return re.sub(
        rf"(?:出勤|到班)至少\s*{COUNT_PATTERN}\s*[日天]|at least {COUNT_PATTERN} (?:attendance days|shifts)\b",
        " ",
        text,
        flags=re.I,
    )


def quantity_in(text: str, topic: Topic) -> tuple[Quantity, str | None]:
    if topic in {Topic.REGULAR_REST, Topic.ANNUAL_LEAVE}:
        amounts = day_amounts(text)
        amount = next(iter(amounts)) if len(amounts) == 1 else None
        if amount is not None and topic == Topic.REGULAR_REST:
            if GUARANTEED_MIN.search(text):
                return Quantity(kind="min", lower=amount, lower_inclusive=True), None
            if POSSIBLE_MAX.search(text):
                return Quantity(kind="max", upper=amount, upper_inclusive=True), None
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
        if fees and (sum_and_currency := monthly_installments(text)):
            return Quantity(kind="exact", value=sum_and_currency[0]), sum_and_currency[
                1
            ]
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
    monetary_text = without_attendance_minimum(text)
    if GUARANTEED_MIN.search(monetary_text):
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
        (
            subtype == Subtype.OVERTIME
            or subtype == Subtype.UNKNOWN
            and re.fullmatch(
                r"(?:we |(?:the )?company )?pays? overtime separately[.!]?",
                text.strip(),
            )
        )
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
    period = period_in(text)
    if topic == Topic.ANNUAL_LEAVE and (window := leave_window(text)):
        period = Period(unit="month", count=str(window[1]))
    return Claim(
        claim_id=f"{paragraph.id}-{sequence}",
        document_id=document.id,
        topic=topic,
        subtype=subtype,
        quantity=quantity,
        currency=currency,
        unit="days" if topic in {Topic.REGULAR_REST, Topic.ANNUAL_LEAVE} else "money",
        period=period,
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
    if monthly_installments(trusted):
        categories = {
            category
            for part in CLAUSE_BREAK.split(normalized(trusted))
            if (category := classification(part)) is not None
        }
        if len(categories) == 1 and next(iter(categories))[0] in {
            Topic.FOOD,
            Topic.ACCOMMODATION,
        }:
            yield 0, len(trusted)
            return
    start = 0
    for match in CLAUSE_BREAK.finditer(paragraph.text):
        if trusted[start : match.start()].strip():
            yield start, match.start()
        start = match.end()
    if trusted[start:].strip():
        yield start, len(paragraph.text)


def without_waived_payment(text: str) -> str:
    return re.sub(
        r"(?:無須|無需|毋須|不必)(?:負擔|分擔|繳費)?(?:或|及)?另(?:行)?(?:支付|繳付|付|繳)",
        " ",
        text,
    )


def collection_in(
    text: str,
) -> Literal["salary_deduction", "separate_payment", "unspecified"]:
    if DEDUCTION.search(without_negated_deduction(text)):
        return "salary_deduction"
    if SEPARATE.search(without_waived_payment(text)):
        return "separate_payment"
    return "unspecified"


def payer_signals(text: str) -> tuple[bool, bool]:
    if WORKER_WAIVER.fullmatch(text.strip()):
        return False, False
    text = re.sub(
        r"\b(?:worker|employee)s? pays? nothing\b"
        r"|\b(?:not|never) (?:paid|covered|borne) by (?:the )?(?:worker|employee|employer|company)",
        "",
        text,
        flags=re.I,
    )
    worker = bool(
        WORKER_PAYS.search(text)
        or "自付" in text
        or DEDUCTION.search(without_negated_deduction(text))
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
        CONDITION_ONLY.search(text)
        or EXCEPTION.search(text)
        or DEPENDENCY.search(text)
        or NONLOCAL_EXCEPTION.search(text)
        or ATTENDANCE.search(text)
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


def leave_table_rows(document: Document) -> dict[str, Claim | None]:
    """Only a directly preceding heading may give a row its topic."""
    rows: dict[str, Claim | None] = {}
    heading = None
    previous_end = 0
    for p in document.paragraphs:
        if HEADING.fullmatch(normalized(p.text).strip()):
            heading = p
            previous_end = 0
            continue
        band = read_band(p.text) if heading else None
        if not heading or not band:
            heading = None
            continue
        # An unconnected row, an unreadable field or overlapping bands
        # must not turn into an unconditional entitlement.
        uncertain = (
            p.reading_status != "readable"
            or heading.reading_status != "readable"
            or band.low < previous_end
        )
        if band.low < previous_end:
            for earlier in rows.values():
                if (
                    earlier is not None
                    and earlier.evidence_spans[-1].paragraph_id == heading.id
                ):
                    earlier.reading_status = "uncertain"
        previous_end = band.high
        rows[heading.id] = None
        rows[p.id] = Claim(
            claim_id=f"{p.id}-1",
            document_id=document.id,
            topic=Topic.ANNUAL_LEAVE,
            subtype=Subtype.LEAVE,
            quantity=Quantity(kind="exact", value=band.days),
            unit="days",
            period=Period(unit="year", count="1"),
            modality="fixed",
            conditions=band.limits(),
            reading_status="uncertain" if uncertain else "readable",
            condition_review_status="reviewed_document_context",
            evidence_spans=[
                Evidence(
                    document_id=document.id,
                    paragraph_id=line.id,
                    start_char=0,
                    end_char=len(line.text),
                    quote=line.text,
                    supports=fields,
                )
                for line, fields in (
                    (p, ["quantity", "unit", "conditions", "modality"]),
                    (heading, ["topic", "subtype", "period"]),
                )
            ],
        )
    return rows


def continued_fee(
    document: Document,
    paragraph: Paragraph,
    start: int,
    end: int,
    index: int,
    previous: Claim,
) -> Claim | None:
    # In "rent: first N months ... ; from month ...", only the topic
    # carries over. The new charge must supply its own period and amount.
    anchor = previous.evidence_spans[0]
    quote = paragraph.text[start:end]
    text = normalized(quote)
    if (
        anchor.paragraph_id != paragraph.id
        or previous.topic not in {Topic.FOOD, Topic.ACCOMMODATION}
        or previous.subtype == Subtype.UNKNOWN
        or paragraph.text[anchor.end_char : start].strip() not in {";", "；"}
        or not TERM_START.search(text)
        or classification(text)
        or not periods_in(text)
        or not any(c.kind == "service_month_end" for c in previous.conditions)
        or not re.search(r"繳|支付|另付|收費|扣|pay|fee|charge", text, re.I)
    ):
        return None
    heading = re.match(r"[^;；。:：]{1,35}[:：]", anchor.quote)
    if not heading or classification(normalized(heading.group())) != (
        previous.topic,
        previous.subtype,
    ):
        return None
    amount, currency = quantity_in(text, previous.topic)
    if amount.kind != "exact" or not currency:
        return None
    return Claim(
        claim_id=f"{paragraph.id}-{index}",
        document_id=document.id,
        topic=previous.topic,
        subtype=previous.subtype,
        quantity=amount,
        currency=currency,
        period=period_in(text),
        unit="money",
        modality="fixed",
        pay_basis="fee",
        payer=payer_in(text),
        collection_method=collection_in(text),
        conditions=conditions_in(text, previous.topic),
        condition_review_status="reviewed_document_context",
        reading_status=paragraph.reading_status,
        evidence_spans=[
            Evidence(
                document_id=document.id,
                paragraph_id=paragraph.id,
                start_char=start,
                end_char=end,
                quote=quote,
                supports=[
                    "quantity",
                    "currency",
                    "unit",
                    "period",
                    "modality",
                    "collection_method",
                    "payer",
                    "conditions",
                ],
            ),
            anchor.model_copy(
                update={
                    "quote": heading.group(),
                    "end_char": anchor.start_char + heading.end(),
                    "supports": ["topic", "subtype", "pay_basis"],
                }
            ),
        ],
    )


def extract_local(request: CompareRequest, documents: list[Document]) -> Extraction:
    claims: list[Claim] = []
    reviews: list[TopicReview] = []
    for document in documents:
        local: list[Claim] = []
        context_only: list[tuple[Paragraph, int, int]] = []
        table = leave_table_rows(document)
        for paragraph in document.paragraphs:
            if paragraph.id in table:
                if row := table[paragraph.id]:
                    local.append(row)
                continue
            for index, (start, end) in enumerate(spans(paragraph), 1):
                claim = make_claim(document, paragraph, start, end, index)
                if claim is None and local:
                    claim = continued_fee(
                        document, paragraph, start, end, index, local[-1]
                    )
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
