"""Match explicit billing or grant contexts without inventing a monthly rate."""

import re
from collections.abc import Set
from decimal import Decimal

from .local_extract import EN_RESIDENT
from .models import Claim, Subtype, Topic
from .text_rules import (
    COUNT_PATTERN,
    CURRENCY,
    MEAL_RATE,
    NUMBER_PATTERN,
    normalized,
    parse_numeric_token,
    without_directives,
)


# Only evidence already accepted by validation reaches comparison.
def wording(claim: Claim) -> str:
    return " ".join(
        normalized(without_directives(s.quote)) for s in claim.evidence_spans
    )


UNRESOLVED = re.compile(
    r"例外|另有|除非|另計|另加|不適用|取消|可能|未定|不含|不住|未滿|暫停|僅限|停工|限於|不得|不需|未達|不參加|不使用|另簽|僅在|額外|以外|加班|週末|假日|季節|超過|少於|低於|八折|折扣|全勤|如有|如遇|否則|只要|僅有|前提|不適用|另收|早班|加收|半價|住宿滿|延長|逾期|不必|不得|無須繳|限住"
    r"|\b(?:unless|except|however|but|only|optional|may|might|excluding|without|never|not|instead|shutdown|subject to|cancelled|depends|overtime|weekends?|holidays?|fewer|more|less|additional|extra|discount|regardless|provided|limited|before|until|after|minimum|maximum|conditional|extension|consecutive|partial|partly|temporary|weekdays?|subsidized|morning|evening)\b"
)
ATTENDANCE_DAYS = re.compile(
    rf"出勤至少\s*({COUNT_PATTERN})\s*[日天]|at least ({COUNT_PATTERN}) attendance days\b"
)
WEEKS = re.compile(
    rf"({COUNT_PATTERN})[- ]weeks? (?:of )?(?:probation|trial)|試用期(?:間)?(?:為|共)?(?:到職後)?\s*({COUNT_PATTERN})\s*(?:週|周)"
)
INSTALLMENTS = re.compile(
    rf"({COUNT_PATTERN}) instal{{1,2}}ments|分({COUNT_PATTERN})期"
)
SHIFT = {
    "late": r"晚班|\blate (?:crew|shift)",
    "night": r"夜班|\b(?:night shift|nights)\b",
    "day": r"白班|\bday shift\b",
}
MEAL = {
    "dinner": r"晚餐|\b(?:dinner|supper)\b",
    "lunch": r"午餐|午間|\b(?:lunch|midday)\b",
    "breakfast": r"早餐|早點|\bbreakfast\b",
}


def tags(text: str, choices: dict[str, str]) -> set[str]:
    return {label for label, pattern in choices.items() if re.search(pattern, text)}


def one_count(text: str, pattern: re.Pattern[str]) -> int | None:
    values = [
        parse_numeric_token(next(g for g in m.groups() if g))
        for m in pattern.finditer(text)
    ]
    if (
        len(values) != 1
        or not (v := values[0])
        or not v.isdigit()
        or not 0 < int(v) <= 366
    ):
        return None
    return int(v)


def billing_context(claim: Claim) -> tuple[str, ...] | None:
    """Resolve a limited set of positive conditions, including the number and unit."""
    text = wording(claim)
    if UNRESOLVED.search(text) or len(re.findall(r"\bif\b|(?:若|如|倘)", text)) > 1:
        return None
    shifts = tags(text, SHIFT)
    days = one_count(text, ATTENDANCE_DAYS)
    if len(shifts) > 1 or (not days and re.search(r"出勤|attendance|workdays?", text)):
        return None
    if claim.topic == Topic.ACCOMMODATION:
        # Do not equate reservation, actual overnight stays and mere assignment.
        if (
            shifts
            or days
            or re.search(
                r"night|reserve|sleep|實際|預約|房型|單人|single|private|days?\b|每日",
                text,
            )
        ):
            return None
        if not re.search(r"試用|probation|trial", text):
            if re.search(
                r"assigned (?:staff )?(?:flat|room|dorm)|分配(?:公司|員工)?(?:公寓|宿舍)",
                text,
            ):
                return ("assigned",)
            if re.search(
                r"入住|住宿者|使用(?:員工|公司)?宿舍|\b(?:residents|live on site|take a bunk|(?:use|live in|stay in) (?:the |a )?(?:staff |company )?dorm(?:itory)?)\b",
                text,
            ):
                return ("resident",)
        if not re.search(
            r"使用(?:合住|員工|公司)?宿舍|use (?:the |a )?(?:shared |staff |company )?dorm",
            text,
        ):
            return None
        if length := one_count(text, WEEKS):
            if not re.search(
                r"試用期間|during .{0,25}probation|of (?:that|the) probation", text
            ):
                return None
            return ("dorm", "probation-weeks", str(length))
        return None
    if claim.topic != Topic.FOOD:
        return None
    meals = tags(text, MEAL)
    if len(meals) > 1:
        return None
    if (
        re.search(r"\b(?:booked|ordered) (?:tray|meal)\b|訂餐者", text)
        and re.search(r"at (?:pickup|collection)|領取.{0,12}時", text)
        and re.search(r"\b(?:meal|tray) costs|當餐|每餐", text)
    ):
        if not shifts and not days and len(meals) == 1:
            return ("pickup", *meals)
        return None
    if (
        not shifts
        and not meals
        and not days
        and re.search(r"meal[- ]plan|登記用膳|報名用餐", text)
        and re.search(r"sign up|enrol|登記|報名", text)
    ):
        return ("meal-plan",)
    if not re.search(
        r"(?:take|join|sign(?:ed)? up for) (?:the |a )?(?:\w+ ){0,2}(?:plan|dinner|supper|lunch|meal)|選用|選購|參加|登記",
        text,
    ):
        return None
    if re.search(r"餐券|meal (?:booklet|ticket)", text):
        start_end = {item.kind: item.value for item in claim.conditions}
        if (
            not shifts
            and not days
            and not meals
            and start_end.get("service_month_start") == "1"
            and start_end.get("service_month_end")
            and one_count(text, INSTALLMENTS) == int(start_end["service_month_end"])
            and re.search(r"payday|發薪", text)
        ):
            return ("meal-ticket", start_end["service_month_end"])
        return None
    if (
        len(meals) != 1
        or len(shifts) != 1
        or re.search(r"至少|at least", text)
        and not days
    ):
        return None
    if days and (days > 31 or not re.search(r"曆月|calendar month", text)):
        return None
    return ("subscription", *meals, *shifts, str(days))


def different_shifts(ad: Claim, contract: Claim) -> bool:
    def applicable(c: Claim) -> set[str]:
        return tags(
            " ".join(
                normalized(without_directives(s.quote))
                for s in c.evidence_spans
                if "quantity" in s.supports
            ),
            SHIFT,
        )

    left, right = applicable(ad), applicable(contract)
    return left != right or len(left) > 1


def same_billing_context(
    ad: Claim, contract: Claim, context: Set[tuple[str, str]]
) -> bool:
    if (
        ad.topic != contract.topic
        or not context
        or any(
            item
            not in {
                ("other", "unspecified"),
                ("attendance", "unspecified"),
                ("probation", "during"),
                ("full_month", "true"),
            }
            for item in context
        )
    ):
        return False
    left = billing_context(ad)
    if not left or left != billing_context(contract):
        return False
    if ("attendance", "unspecified") in context and not (
        left[0] == "subscription" and left[-1] != "None"
    ):
        return False
    if ("probation", "during") in context and left[0] != "dorm":
        return False
    return True


def different_rate_units(ad: Claim, contract: Claim) -> bool:
    """Recognise a conflicting denominator without inventing hours or meals."""
    for rate, periodic in ((ad, contract), (contract, ad)):
        if (
            periodic.period.unit not in {"day", "week", "month", "year"}
            or rate.period.unit is not None
        ):
            continue
        text = wording(rate)
        if rate.topic == Topic.INCOME and re.search(
            r"\b(?:per hour|hourly)\b|時薪|每小時", text
        ):
            return True
        if rate.topic == Topic.FOOD and MEAL_RATE.search(text):
            return True
    return False


# Only unqualified single-meal price lines. A meal plan, a particular
# shift, or a monthly deduction schedule needs its own evidence.
PRICE = rf"(?:{CURRENCY}\s*{NUMBER_PATTERN}\s*元?|{NUMBER_PATTERN}\s*{CURRENCY})"
SINGLE_MEAL = re.compile(
    rf"(?:(?:meal|food)(?: fee| charge| price| cost)?\s*[:|]?\s*|(?:workers|employees) pay )?"
    rf"(?:{PRICE}\s*(?:per meal|a meal|(?:for )?each meal|/meal)|(?:each|per) meal\s*(?:costs?|is|[:|])?\s*{PRICE})"
    rf"|(?:伙食費|餐費|膳費|餐資|勞工|員工)?\s*[:|]?\s*每一?餐(?:伙食費|餐費|膳費|餐資)?\s*(?:為|收取|支付|付|[:|])?\s*{PRICE}",
    re.I,
)


def same_event(ad: Claim, contract: Claim) -> bool:
    """A one-off grant or single pickup is comparable only to that same event."""
    if any(
        c.period.unit is not None or c.period.count is not None for c in (ad, contract)
    ):
        return False
    if ad.topic == Topic.FOOD:
        if all(SINGLE_MEAL.fullmatch(wording(c).strip(" .。")) for c in (ad, contract)):
            return True
        key = billing_context(ad)
        return bool(key and key[0] == "pickup" and key == billing_context(contract))
    if ad.topic != Topic.ANNUAL_LEAVE:
        return False
    for c in (ad, contract):
        text = wording(c)
        if not any(
            x.kind == "service_threshold" for x in c.conditions
        ) or UNRESOLVED.search(text):
            return False
        if not re.search(
            r"\b(?:credit(?:s|ed)?|grant(?:ed)?|on that date)\b|核給|當日|一次給付|登錄",
            text,
        ):
            return False
        if re.search(
            r"每年|每月|每週|年年|\b(?:per|each|every|annually|yearly|monthly)\b", text
        ):
            return False
    return True


def dorm_payer_conflict(ad: Claim, contract: Claim) -> bool:
    """A whole-term coverage promise conflicts with a documented resident charge.

    Neither a zero amount nor a monetary difference follows from who pays.
    Require both obligations in full and a common use condition.
    """
    if not all(
        c.subtype == Subtype.ACCOMMODATION
        and c.modality in {"fixed", "unknown"}
        and all(item.kind in {"throughout_contract", "other"} for item in c.conditions)
        and billing_context(c) == ("resident",)
        for c in (ad, contract)
    ):
        return False
    covered, paid = (ad, contract) if ad.payer == "employer" else (contract, ad)
    if (
        covered.payer != "employer"
        or covered.period.unit != "contract"
        or covered.quantity.kind not in ("text", "unknown")
        or paid.payer != "worker"
        or paid.period.unit != "month"
        or paid.period.count != "1"
        or paid.quantity.kind != "exact"
        or not paid.quantity.value
        or Decimal(paid.quantity.value) <= 0
    ):
        return False
    promise, charge = wording(covered), wording(paid)
    return bool(
        re.search(
            r"(?:employer|company|factory) (?:pays|covers) the (?:entire|full) (?:bed charge|rent|accommodation fee|dorm(?:itory)? fee|housing fee)|(?:雇主|公司)全額負擔(?:房租|住宿費|宿舍費)",
            promise,
        )
        and re.search(
            r"(?:whole|entire|full) (?:employment|contract) (?:term|period)|throughout (?:your|the) (?:contract|employment)|全期|整個契約期間",
            promise,
        )
        and not re.search(
            r"deduct|reimburse|repay|recover|contribut|except|subsid|扣|退還|償還|部分|補助",
            promise,
        )
        and re.search(
            rf"(?:使用者|住宿者|勞工|員工|本人).{{0,10}}(?:繳|支付|負擔)|(?:residents?|workers?|employees?|you|{EN_RESIDENT}) (?:must |shall )?pays?\b",
            charge,
        )
        and not re.search(r"免|補助|不繳|無須|毋須|waived|free|refund", charge)
    )
