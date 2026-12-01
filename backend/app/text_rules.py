import re
import unicodedata
from collections.abc import Iterable

from .models import DecimalText

NUMBER_PATTERN = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
CHINESE_NUMBER = r"[零〇一二兩三四五六七八九十百千萬万億亿]+"
COUNT_PATTERN = rf"(?:{NUMBER_PATTERN}|{CHINESE_NUMBER}|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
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
CURRENCY = r"(?:NT\$|NTD|TWD|新[臺台]幣|USD|US\$|JPY|EUR|PHP|HKD|CNY|人民幣)"
CURRENCY_MENTION = re.compile(rf"(?<![a-z]){CURRENCY}(?![a-z])", re.I)
MONEY = re.compile(
    rf"(?P<currency>{CURRENCY})\s*(?P<amount>{NUMBER_PATTERN})(?![\d/A-Za-z]|[.,]\d)"
    rf"|(?<![\w.,+\-/−])(?P<suffix_amount>{NUMBER_PATTERN})\s*(?P<suffix_currency>{CURRENCY})(?![A-Za-z])",
    re.I,
)
FREE = re.compile(
    r"\bfree\b(?!\s+(?:to|time))|\b(?:at no charge|no (?:charge|cost|fee)|waived)\b"
    r"|免費|免收|不收取|(?:無[需須]|不必)(?:支付|負擔)",
    re.I,
)
NEGATED_FREE = re.compile(
    r"\b(?:not|never) (?:free|waived|at no charge)|(?:not|never) (?:fully )?covered by (?:the )?employer|非免費|不免費|並非免費|不免收|並非無[需須]",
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
    if NEGATED_FREE.search(text):
        return False
    return (
        bool(FREE.search(text))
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
        return int(token[:-2])
    tens, sep, last = token.replace("-", " ").partition(" ")
    if sep and tens in ENGLISH_TENS and last in ORDINAL_VALUES:
        return ENGLISH_TENS[tens] + ORDINAL_VALUES[last]
    return ORDINAL_VALUES.get(token)


def currency_code(raw: str) -> str:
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
            amount := parse_count(match.group("amount") or match.group("suffix_amount"))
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
