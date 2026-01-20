from __future__ import annotations

from datetime import datetime, date, time
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Moscow")


def now_local() -> datetime:
    return datetime.now(tz=TZ)


def to_utc(dt_local: datetime) -> datetime:
    return dt_local.astimezone(ZoneInfo("UTC"))


def to_local(dt_utc: datetime) -> datetime:
    return dt_utc.astimezone(TZ)


def combine_local(d: date, t: time) -> datetime:
    return datetime(d.year, d.month, d.day, t.hour, t.minute, tzinfo=TZ)


def strike(text: str) -> str:
    # В InlineKeyboardButton HTML не парсится, поэтому используем combining long stroke overlay
    # Пример: "12" -> "1̶2̶"
    return "".join(ch + "\u0336" for ch in text)
