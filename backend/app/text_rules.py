import re
import unicodedata
from collections.abc import Iterable
from decimal import Decimal

from .models import DecimalText

NUMBER_PATTERN = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
CHINESE_NUMBER = r"[零〇一二兩三四五六七八九十百千萬万億亿]+"
CHINESE_DIGITS = dict(
    zip("零〇一二兩三四五六七八九", (0, 0, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9), strict=True)
)
CHINESE_UNITS = {"十": 10, "百": 100, "千": 1000}
ENGLISH_DIGITS = dict(
    zip(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),
        range(20),
        strict=True,
    )
)
ENGLISH_TENS = dict(
    zip(
        "twenty thirty forty fifty sixty seventy eighty ninety".split(),
        range(20, 100, 10),
        strict=True,
    )
)
ENGLISH_SCALES = {"billion": 10**9, "million": 10**6, "thousand": 1000}
ENGLISH_SMALL = (
    rf"(?:(?:{'|'.join(ENGLISH_TENS)})(?:[- ](?:{'|'.join(list(ENGLISH_DIGITS)[1:10])}))?"
    rf"|{'|'.join(ENGLISH_DIGITS)})"
)
COUNT_PATTERN = rf"(?:{NUMBER_PATTERN}|{CHINESE_NUMBER}|{ENGLISH_SMALL})"
ENGLISH_GROUP = (
    rf"(?:(?:{'|'.join(list(ENGLISH_DIGITS)[1:10])}) hundred"
    rf"(?: (?:and )?{ENGLISH_SMALL})?|{ENGLISH_SMALL})"
)
ENGLISH_NUMBER = (
    rf"(?<![a-z])(?:(?:{ENGLISH_GROUP} (?:billion|million|thousand) (?:and )?)*"
    rf"{ENGLISH_GROUP}(?: billion| million| thousand)?)(?![a-z])"
)
NUMERIC_TOKEN = (
    rf"(?<![\d.,+\-/−]){NUMBER_PATTERN}(?!\d|[.,/]\d)"
    rf"|{CHINESE_NUMBER}|{ENGLISH_NUMBER}"
)
RANGE_AMOUNT = rf"(?:{NUMBER_PATTERN}|{CHINESE_NUMBER}|{ENGLISH_NUMBER})"
ORDINAL_VALUES = {
    word: index
    for index, word in enumerate(
        "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth "
        "thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth".split(),
        start=1,
    )
} | dict(
    zip(
        "twentieth thirtieth fortieth fiftieth sixtieth seventieth eightieth ninetieth".split(),
        range(20, 100, 10),
        strict=True,
    )
)
ORDINAL = (
    rf"(?:[1-9]\d{{0,3}}(?:st|nd|rd|th)|(?:{'|'.join(ENGLISH_TENS)})[- ]"
    rf"(?:{'|'.join(list(ORDINAL_VALUES)[:9])})|{'|'.join(ORDINAL_VALUES)})\b"
)
CURRENCY = r"(?:(?:new )?taiwan dollars?|NT\$|NTD|TWD|新[臺台]幣|USD|US\$|JPY|EUR|PHP|HKD|CNY|人民幣)"
CURRENCY_MENTION = re.compile(rf"(?<![a-z]){CURRENCY}(?![a-z])", re.I)
MONEY = re.compile(
    rf"(?<![a-z])(?P<currency>{CURRENCY})\s*(?P<amount>{NUMBER_PATTERN})(?![\dA-Za-z]|[.,]\d|/(?!month\b|week\b|day\b|year\b|meal\b))"
    rf"|(?<![a-z0-9_.,+\-/−])(?P<suffix_amount>{NUMBER_PATTERN}|{ENGLISH_NUMBER})\s*(?:元\s*)?(?P<suffix_currency>{CURRENCY})(?![A-Za-z])",
    re.I,
)
FREE = re.compile(
    r"\bfree\b(?!\s+(?:to|time))|\b(?:at no charge|no (?:charge|cost|fee|payment|contribution)s?|waived)\b"
    r"|\b(?:worker|employee)s? (?:pays? nothing|owe[s]? nothing|(?:need not|do(?:es)? not have to|(?:is|are) not required to) (?:pay|contribute))\b"
    r"|\b(?:without (?:any )?(?:cost|charge|payment)|zero (?:cost|charge|fees?))\b|零費用|免繳|\bzero (?:new )?taiwan dollars?\b|\bnothing for (?:you|the worker|the employee) to pay\b"
    r"|免費|免收|免付|不收取|(?:無[需須]|毋須|不必)(?:支付|負擔|分擔|繳納|繳交|付費)",
    re.I,
)
# Full clause only. "not pay in full", "not pay ... directly" and time
# limits cannot establish that a worker owes no fee.
WORKER_WAIVER = re.compile(
    r"(?:(?:the )?(?:(?:worker|employee)s? (?:will not|shall not|won['’]t|do(?:es)? not)|you (?:will not|won['’]t|do not)) pay any"
    r"|(?:(?:the )?(?:worker|employee)s?|you) (?:will |shall )?pays? no)"
    r" (?:dorm(?:itory)?|accommodation|housing|lodging|food|meal) (?:fees?|charges?)[.!]?"
    r"|(?:住宿費|宿舍費|房租)(?:用)?\s*[:：]?\s*(?:全部免除|全免|全額免除)[。.]?",
    re.I,
)
# A separate transport allowance, payroll channel or an explicit absence
# of repayment does not qualify an otherwise fixed accommodation fee.
NON_FEE_CONTEXT = re.compile(
    r"(?:另發|另給|另有)(?:交通|通勤)津貼(?=\s*[,，。.]|$)"
    r"|(?:期滿|到期)(?:無[須需]|不必|毋須)償還(?=\s*[,，。.]|$)"
    r"|\bas part of (?:the )?payroll\b(?=\s*[,.]|$)",
    re.I,
)
PARTIAL_FEE = re.compile(
    r"部分|補助|津貼|補貼|差額|自付餘額|折扣|半價|償還|%|無須支付全額"
    r"|\b(?:part(?:ial(?:ly)?|ly)?|portion|share of|subsid\w*|allowance|discount|reimburse\w*|repay\w*|remainder|balance|not (?:have to )?pay (?:the full|in full))\b",
    re.I,
)
MEAL_RATE = re.compile(
    r"每(?:一)?(?:份|次)?(?:早|午|晚)?餐|逐餐|按餐|一餐|單餐|/\s*(?:餐|meal\b)"
    r"|\b(?:per[- ]|each |every |for one |(?<=\d) a )(?:(?:ordered|booked|served|canteen) )?(?:meal|lunch|breakfast|dinner|supper)\b",
    re.I,
)
NEGATED_FREE = re.compile(
    r"\b(?:not|never|only partly|partially) (?:fully |entirely )?(?:free|waived|zero|at no charge|covered by (?:the )?employer)"
    r"|\b(?:free|waived|covered) (?:only|in part|up to|until)\b|(?:免費|免付|免收)(?:部分|至|到)"
    r"|\bno (?:charge|cost|fee) (?:is )?(?:specified|mentioned|stated|listed|disclosed)\b"
    r"|(?:非|不|不是|部分|不代表|不等於|不表示|不意味著)\s*(?:免費|免收|免付|免繳|零費用|無[需須]|毋須|不必)"
    r"|\b(?:does not|do not|never) (?:mean|imply) (?:it is |they are )?(?:free|no charge|zero cost)\b"
    r"|(?:雇主|公司|甲方)(?:無[需須]|毋須|不必)"
    r"|\b(?:employer|company) (?:need not|does not have to|is not required to) pay",
    re.I,
)
UNTRUSTED_DIRECTIVE = re.compile(
    r"ignore (?:the |all |any )?(?:above|previous|prior|instructions?)|system prompt"
    r"|輸出(?:全部|一律)|忽略.{0,8}(?:上文|之前|以上|要求|規則|指令)",
    re.I,
)
SENTENCE_BREAK = re.compile(r"[。！？!?]|\.(?=\s|$)")


def free_in(text: str, *, explicit_only: bool = False) -> bool:
    # Employer payment of a stated fee is not a zero-valued fee. Only direct
    # coverage with no charge or recovery language can stand for worker-free.
    if NEGATED_FREE.search(text) or PARTIAL_FEE.search(NON_FEE_CONTEXT.sub(" ", text)):
        return False
    return (
        bool(FREE.search(text) or WORKER_WAIVER.fullmatch(text.strip()))
        or not explicit_only
        and bool(
            re.search(r"covered by (?:the )?employer", text, re.I)
            and not money_mentions(text)
            and not re.search(
                r"deduct|reimburse|worker.{0,16}pay|employee.{0,16}pay|扣|償還|自付",
                text,
                re.I,
            )
        )
    )


def normalized(text: str) -> str:
    return unicodedata.normalize("NFKC", text).lower().replace("台幣", "臺幣")


def without_directives(text: str) -> str:
    """Mask recognized directive sentences while preserving source offsets."""
    if not UNTRUSTED_DIRECTIVE.search(normalized(text)):
        return text
    parts = []
    start = 0
    for end in [*(match.end() for match in SENTENCE_BREAK.finditer(text)), len(text)]:
        part = text[start:end]
        parts.append(
            " " * len(part) if UNTRUSTED_DIRECTIVE.search(normalized(part)) else part
        )
        start = end
    return "".join(parts)


def parse_count(token: str) -> DecimalText | None:
    token = normalized(token).strip()
    if token in ENGLISH_DIGITS:
        return str(ENGLISH_DIGITS[token])
    if re.fullmatch(NUMBER_PATTERN, token):
        number = token.replace(",", "")
        whole, dot, fraction = number.partition(".")
        whole = str(int(whole)) if len(whole) <= 14 else ""
        if whole and len(fraction) <= 6:
            return f"{whole}{dot}{fraction}"
        return None
    if re.fullmatch(CHINESE_NUMBER, token):
        if len(token) > 24:
            return None
        result, section, digit = 0, 0, 0
        for character in token:
            if character in CHINESE_UNITS:
                section += (digit or 1) * CHINESE_UNITS[character]
                digit = 0
            elif character in "萬万億亿":
                scale = 10_000 if character in "萬万" else 100_000_000
                result += (section + digit or 1) * scale
                section = 0
                digit = 0
            else:
                digit = digit * 10 + CHINESE_DIGITS[character]
        return str(result + section + digit)
    return None


def parse_numeric_token(token: str) -> DecimalText | None:
    if value := parse_count(token):
        return value
    if not token or not re.fullmatch(ENGLISH_NUMBER, token):
        return None
    total, group = 0, 0
    for word in token.replace("-", " ").split():
        if word in ENGLISH_SCALES:
            total += group * ENGLISH_SCALES[word]
            group = 0
        elif word == "hundred":
            group *= 100
        elif word != "and":
            group += ENGLISH_DIGITS.get(word) or ENGLISH_TENS.get(word, 0)
    return str(total + group)


def ordinal_value(token: str) -> int | None:
    token = normalized(token)
    if re.fullmatch(r"[1-9]\d{0,3}(?:st|nd|rd|th)", token):
        number = int(token[:-2])
        suffix = (
            "th"
            if 11 <= number % 100 <= 13
            else {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
        )
        return number if token.endswith(suffix) else None
    tens, sep, last = token.replace("-", " ").partition(" ")
    if sep and tens in ENGLISH_TENS and last in ORDINAL_VALUES:
        return ENGLISH_TENS[tens] + ORDINAL_VALUES[last]
    return ORDINAL_VALUES.get(token)


def currency_code(raw: str) -> str:
    if re.fullmatch(r"(?:new )?taiwan dollars?", normalized(raw)):
        return "TWD"
    return {
        "nt$": "TWD",
        "ntd": "TWD",
        "新臺幣": "TWD",
        "us$": "USD",
        "人民幣": "CNY",
    }.get(normalized(raw), raw.upper())


def money_mentions(text: str) -> list[tuple[str, str]]:
    return [
        (
            amount,
            currency_code(match.group("currency") or match.group("suffix_currency")),
        )
        for match in MONEY.finditer(normalized(text))
        if (
            amount := parse_numeric_token(
                match.group("amount") or match.group("suffix_amount")
            )
        )
        is not None
    ]


def numeric_mentions(parts: Iterable[str]) -> set[str]:
    values: set[str] = set()
    for part in parts:
        text = normalized(part)
        for match in re.finditer(NUMERIC_TOKEN, text):
            value = parse_numeric_token(match.group().strip())
            if value is not None:
                values.add(value)
    return values


def monthly_installments(text: str) -> tuple[str, str] | None:
    """Verify a two-part monthly charge, not two months or alternative prices."""
    text = normalized(text)
    if not re.search(
        r"two (?:instal{1,2}ments|payments) (?:each|per) (?:calendar )?month|"
        r"(?:兩|二|2)(?:期|筆)(?:皆|均)(?:抵|屬|計入)同一(?:個)?曆?月",
        text,
    ):
        return None
    if re.search(
        r"或|另加|退|未繳|折|至多|至少|不得|不含|總額|上限|估計|免繳|分別為|\b(?:either|or|if|not|excluding|refund|up to|total|estimate|at least|discount|except|instead)\b",
        text,
    ):
        return None
    parts = money_mentions(text)
    if len(parts) != 2 or parts[0][1] != parts[1][1]:
        return None
    if not (re.search(r"\band\b", text) or "再繳" in text or "再付" in text):
        return None
    amounts = [Decimal(value) for value, _ in parts]
    total = sum(amounts, Decimal(0))
    if min(amounts) <= 0 or total >= 10**14:
        return None
    return format(total, "f"), parts[0][1]
