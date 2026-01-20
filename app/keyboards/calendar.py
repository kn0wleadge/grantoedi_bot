from __future__ import annotations

import calendar as pycal
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.services.schedule import slots_for_day, filter_past_slots_for_today
from app.utils.dt import strike, now_local


@dataclass(frozen=True)
class CalendarView:
    year: int
    month: int


def _month_bounds_local(view: CalendarView) -> tuple[datetime, datetime]:
    first = date(view.year, view.month, 1)
    if view.month == 12:
        nxt = date(view.year + 1, 1, 1)
    else:
        nxt = date(view.year, view.month + 1, 1)

    # границы по датам; часовой пояс будет добавлен на уровне конвертации в UTC в хендлере
    return (
        datetime(first.year, first.month, first.day, 0, 0, 0),
        datetime(nxt.year, nxt.month, nxt.day, 0, 0, 0),
    )


def build_calendar_keyboard(
    *,
    view: CalendarView,
    available_days: dict[date, bool],
    min_date: date,
    max_date: date,
) -> InlineKeyboardMarkup:
    cal = pycal.Calendar(firstweekday=0)  # Mon
    month_days = cal.monthdayscalendar(view.year, view.month)

    header = f"{view.year}-{view.month:02d}"
    kb: list[list[InlineKeyboardButton]] = []

    kb.append([
        InlineKeyboardButton(text="‹", callback_data=f"cal:prev:{header}"),
        InlineKeyboardButton(text=header, callback_data="noop"),
        InlineKeyboardButton(text="›", callback_data=f"cal:next:{header}"),
    ])

    kb.append([
        InlineKeyboardButton(text=t, callback_data="noop")
        for t in ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
    ])

    for week in month_days:
        row: list[InlineKeyboardButton] = []
        for day in week:
            if day == 0:
                row.append(InlineKeyboardButton(text=" ", callback_data="noop"))
                continue

            d = date(view.year, view.month, day)
            if d < min_date or d > max_date:
                row.append(InlineKeyboardButton(text=" ", callback_data="noop"))
                continue

            is_available = available_days.get(d, False)
            label = f"{day:02d}"
            if not is_available:
                row.append(InlineKeyboardButton(text=strike(label), callback_data="noop"))
            else:
                row.append(InlineKeyboardButton(text=label, callback_data=f"cal:pick:{d.isoformat()}"))
        kb.append(row)

    kb.append([InlineKeyboardButton(text="Отмена", callback_data="booking:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=kb)


def compute_day_availability(
    *,
    d: date,
    taken_hours: set[int],
) -> bool:
    times = filter_past_slots_for_today(d, slots_for_day(d))
    if not times:
        return False
    for t in times:
        if t.hour not in taken_hours:
            return True
    return False


def default_horizon() -> tuple[date, date]:
    today = now_local().date()
    return today, today + timedelta(days=60)
