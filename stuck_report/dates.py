import datetime as dt
import re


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


def parse_iso_date(value: str) -> dt.date:
    match = _ISO_RE.match(value)
    if not match:
        raise ValueError("expected YYYY-MM-DD")
    year, month, day = (int(part) for part in match.groups())
    return dt.date(year, month, day)


def parse_status_date(value: str) -> dt.date:
    text = value.strip()

    match = _ISO_RE.match(text)
    if match:
        year, month, day = (int(part) for part in match.groups())
        return dt.date(year, month, day)

    match = _DMY_RE.match(text)
    if match:
        day_text, month_text, year_text = match.groups()
        month = _MONTHS.get(month_text.lower())
        if month is None:
            raise ValueError(f"unknown month abbreviation: {month_text}")
        return dt.date(int(year_text), month, int(day_text))

    match = _US_RE.match(text)
    if match:
        month_text, day_text, year_text = match.groups()
        return dt.date(int(year_text), int(month_text), int(day_text))

    raise ValueError(f"unsupported date format: {value!r}")
