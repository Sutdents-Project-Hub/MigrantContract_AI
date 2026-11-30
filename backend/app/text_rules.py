import re
import unicodedata
from collections.abc import Iterable

from .models import DecimalText

NUMBER_PATTERN = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
CHINESE_NUMBER = r"[零〇一二兩三四五六七八九十百千]+"
COUNT_PATTERN = rf"(?:{NUMBER_PATTERN}|{CHINESE_NUMBER}|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
NUMBER = re.compile(rf"(?<![\w.,+\-/−])({NUMBER_PATTERN})(?![\d,.])", re.ASCII)
CHINESE_DIGITS = dict(
    zip("零〇一二兩三四五六七八九", (0, 0, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9), strict=True)
)
CHINESE_UNITS = {"十": 10, "百": 100, "千": 1000}
ENGLISH_DIGITS = dict(
    zip(
        "zero one two three four five six seven eight nine ten eleven twelve".split(),
        range(13),
        strict=True,
    )
)
CURRENCY = r"(?:NT\$|NTD|TWD|新[臺台]幣|USD|US\$|JPY|EUR|PHP|HKD|CNY|人民幣)"
MONEY = re.compile(
    rf"(?P<currency>{CURRENCY})\s*(?P<amount>{NUMBER_PATTERN})(?![\d/A-Za-z]|[.,]\d)"
    rf"|(?<![\w.,+\-/−])(?P<suffix_amount>{NUMBER_PATTERN})\s*(?P<suffix_currency>{CURRENCY})(?![A-Za-z])",
    re.I,
)
FREE = re.compile(
    r"\b(?:free|at no charge|no (?:charge|cost|fee)|waived)\b|免費|免收|不收取|無[需須](?:支付|負擔)",
    re.I,
)
NEGATED_FREE = re.compile(
    r"\b(?:not|never) (?:free|waived|at no charge)|(?:not|never) (?:fully )?covered by (?:the )?employer|非免費|不免費|並非免費|不免收|並非無[需須]",
    re.I,
)


def free_in(text: str) -> bool:
    # Employer payment of a stated fee is not a zero-valued fee. Only direct
    # coverage with no charge or recovery language can stand for worker-free.
    if NEGATED_FREE.search(text):
        return False
    return bool(FREE.search(text)) or bool(
        re.search(r"covered by (?:the )?employer", text, re.I)
        and not money_mentions(text)
        and not re.search(
            r"deduct|reimburse|worker.{0,16}pay|employee.{0,16}pay|扣|償還|自付",
            text,
            re.I,
        )
    )


def normalized(text: str) -> str:
    return unicodedata.normalize("NFKC", text).lower().replace("台幣", "臺幣")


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
        if len(token) > 8:
            return None
        result, digit = 0, 0
        for character in token:
            if character in CHINESE_UNITS:
                result += (digit or 1) * CHINESE_UNITS[character]
                digit = 0
            else:
                digit = digit * 10 + CHINESE_DIGITS[character]
        return str(result + digit)
    return None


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
        values.update(value for amount, _ in money_mentions(part) for value in [amount])
        for word, digit in ENGLISH_DIGITS.items():
            if re.search(rf"\b{word}\b", text):
                values.add(str(digit))
        for match in re.finditer(
            rf"(?<![\d.,+\-/−])({NUMBER_PATTERN})(?![\d.,/])|{CHINESE_NUMBER}", text
        ):
            value = parse_count(match.group())
            if value is not None:
                values.add(value)
    return values
