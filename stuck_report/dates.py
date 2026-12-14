import datetime as dt
import re
from typing import Optional


_MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

_ISO_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_DMY_RE = re.compile(r"^(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})$")
_US_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


class DateParseError(ValueError):
    def __init__(self, message: str, kind: str):
        super().__init__(message)
        self.kind = kind


def parse_iso_date(value: str) -> dt.date:
    match = _ISO_RE.match(value)
    if not match:
        raise ValueError("expected YYYY-MM-DD")
    year, month, day = (int(part) for part in match.groups())
    return dt.date(year, month, day)


def _checked_date(year: int, month: int, day: int, original: str) -> dt.date:
    try:
        return dt.date(year, month, day)
    except ValueError as exc:
        raise DateParseError(
            f"invalid calendar date {original!r}: {exc}", "invalid"
        ) from None


def _reject_future(date: dt.date, original: str, as_of: Optional[dt.date]) -> dt.date:
    if as_of is not None and date > as_of:
        raise DateParseError(
            f"future Status Date {original.strip()!r} is after As-of Date "
            f"{as_of.isoformat()}",
            "future",
        )
    return date


def parse_status_date(value: str, as_of: Optional[dt.date] = None) -> dt.date:
    text = value.strip()

    match = _ISO_RE.match(text)
    if match:
        year, month, day = (int(part) for part in match.groups())
        parsed = _checked_date(year, month, day, value)
        return _reject_future(parsed, value, as_of)

    match = _DMY_RE.match(text)
    if match:
        day_text, month_text, year_text = match.groups()
        month = _MONTHS.get(month_text.lower())
        if month is None:
            raise DateParseError(
                f"invalid calendar date {value!r}: unknown English month "
                f"abbreviation {month_text!r}",
                "invalid",
            )
        parsed = _checked_date(int(year_text), month, int(day_text), value)
        return _reject_future(parsed, value, as_of)

    match = _US_RE.match(text)
    if match:
        month_text, day_text, year_text = match.groups()
        month = int(month_text)
        day = int(day_text)
        if month > 12 and day <= 12:
            raise DateParseError(
                f"ambiguous date {value!r} looks day-first; day-first dates are "
                "not accepted",
                "ambiguous",
            )
        parsed = _checked_date(int(year_text), month, day, value)
        return _reject_future(parsed, value, as_of)

    raise DateParseError(
        f"unsupported Status Date format {value!r}; expected YYYY-MM-DD, "
        "D Mon YYYY, or M/D/YYYY",
        "unsupported",
    )
