"""Parse explicit service bands under a paid annual leave heading.

A band is stated in completed months [low, high). Working month numbers
are one-based, hence both bounds move by one in the comparison engine.
"""

import re
from dataclasses import dataclass

from .models import Condition
from .text_rules import COUNT_PATTERN, normalized, parse_numeric_token

HEADING = re.compile(
    r"(?:特別休假|特休|年假|年度特休|年資與特休天數|(?:paid )?annual (?:paid )?leaves?(?: entitlement)?)\s*[:：]?"
    r"|(?!(?:.*\b(?:not|except|unless|unpaid|without|if|only)\b|.*\d))"
    r"[^.:;]{0,180}\bshall be granted annual (?:paid )?leaves? "
    r"(?:on an annual basis )?(?:based on|under) the following conditions:",
    re.I,
)
PREFIX = r"(?:(?:[一二三四五六七八九十]+、|\d{1,2}[.)、])\s*)?"
ZH_ROW = re.compile(
    PREFIX
    + rf"(?P<low>{COUNT_PATTERN})\s*(?P<a>個?月|年)以上\s*(?P<high>{COUNT_PATTERN})\s*(?P<b>個?月|年)未滿(?:者)?\s*[,、:|]\s*(?:每年)?(?P<days>{COUNT_PATTERN})\s*[日天][。.]?"
)
EN_ROW = re.compile(
    PREFIX
    + rf"(?P<days>{COUNT_PATTERN}) days?(?: of (?:paid )?annual leave)? for (?:service|employment) of (?P<low>{COUNT_PATTERN}) (?P<a>years?|months?) or more but less than (?P<high>{COUNT_PATTERN}) (?P<b>years?|months?)\.?"
)
ZH_INLINE = re.compile(
    rf"(?:任職|服務|年資|到職)滿\s*(?P<low>{COUNT_PATTERN})\s*(?P<a>個?月|年)"
    rf"\s*[,、]?\s*未滿\s*(?P<high>{COUNT_PATTERN})\s*(?P<b>個?月|年)(?:者)?\s*[,、:]?\s*"
    rf"(?:享有|給予)?(?:帶薪|有薪)?(?:特休|特別休假|年假)\s*[:為]?\s*(?P<days>{COUNT_PATTERN})\s*[日天][。.]?"
)


@dataclass(frozen=True)
class Band:
    low: int
    high: int
    days: str

    def limits(self) -> list[Condition]:
        return [
            Condition(kind="service_month_start", value=str(self.low + 1)),
            Condition(kind="service_month_end", value=str(self.high)),
        ]


def read_band(text: str) -> Band | None:
    text = normalized(text).strip()
    match = (
        ZH_ROW.fullmatch(text) or EN_ROW.fullmatch(text) or ZH_INLINE.fullmatch(text)
    )
    if not match:
        return None
    values = []
    for key in ("low", "high", "days"):
        value = parse_numeric_token(match[key])
        if value is None or not value.isdigit() or len(value) > 4:
            return None
        values.append(int(value))
    low, high, days = values
    low *= 12 if match["a"] in ("year", "years", "年") else 1
    high *= 12 if match["b"] in ("year", "years", "年") else 1
    if 0 <= low < high <= 1200 and 0 < days <= 366:
        return Band(low, high, str(days))
    return None
