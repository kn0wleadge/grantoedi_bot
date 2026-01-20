import re
from datetime import time

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_PHONE_CLEAN_RE = re.compile(r"[^\d+]")
_TIME_RE = re.compile(r"^\s*(\d{2})[:\s-](\d{2})\s*$")

def normalize_contact(text: str) -> str | None:
    raw = text.strip()

    if "@" in raw:
        return raw if _EMAIL_RE.match(raw) else None

    # телефон: допускаем + и цифры, чистим пробелы/скобки/дефисы
    cleaned = _PHONE_CLEAN_RE.sub("", raw)
    if cleaned.startswith("++"):
        return None
    if cleaned.startswith("+"):
        digits = cleaned[1:]
    else:
        digits = cleaned

    if not digits.isdigit():
        return None
    if len(digits) < 10 or len(digits) > 15:
        return None

    return "+" + digits if cleaned.startswith("+") else digits

def parse_time_hhmm(text: str) -> time | None:
    m = _TIME_RE.match(text)
    if not m:
        return None
    hh = int(m.group(1))
    mm = int(m.group(2))
    if hh < 0 or hh > 23:
        return None
    if mm < 0 or mm > 59:
        return None
    return time(hour=hh, minute=mm)