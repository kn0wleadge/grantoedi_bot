from __future__ import annotations

import calendar as pycal
from dataclasses import dataclass
from datetime import date, timedelta

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.utils.dt import now_local


@dataclass(frozen=True)
class CalendarView:
    year: int
    month: int


def _shift_month(view: CalendarView, delta: int) -> CalendarView:
    y, m = view.year, view.month + delta
    while m < 1:
        m += 12
        y -= 1
    while m > 12:
        m -= 12
        y += 1
    return CalendarView(year=y, month=m)


def default_horizon() -> tuple[date, date]:
    today = now_local().date()
    return today, today + timedelta(days=180)


def build_schedule_calendar_keyboard(*, view: CalendarView) -> InlineKeyboardMarkup:
    min_d, max_d = default_horizon()
    cal = pycal.Calendar(firstweekday=0)
    month_days = cal.monthdayscalendar(view.year, view.month)

    header = f"{view.year}-{view.month:02d}"
    kb: list[list[InlineKeyboardButton]] = []

    kb.append([
        InlineKeyboardButton(text="‹", callback_data=f"scal:prev:{header}"),
        InlineKeyboardButton(text=header, callback_data="noop"),
        InlineKeyboardButton(text="›", callback_data=f"scal:next:{header}"),
    ])

    kb.append([InlineKeyboardButton(text=t, callback_data="noop") for t in ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]])

    for week in month_days:
        row = []
        for day in week:
            if day == 0:
                row.append(InlineKeyboardButton(text=" ", callback_data="noop"))
                continue
            d = date(view.year, view.month, day)
            if d < min_d or d > max_d:
                row.append(InlineKeyboardButton(text=" ", callback_data="noop"))
                continue
            row.append(InlineKeyboardButton(text=f"{day:02d}", callback_data=f"scal:pick:{d.isoformat()}"))
        kb.append(row)

    kb.append([InlineKeyboardButton(text="Отмена ❌", callback_data="scal:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=kb)


def view_from_iso(ym: str) -> CalendarView:
    y, m = ym.split("-")
    return CalendarView(year=int(y), month=int(m))


def initial_view() -> CalendarView:
    nl = now_local()
    return CalendarView(year=nl.year, month=nl.month)


__all__ = ["CalendarView", "build_schedule_calendar_keyboard", "view_from_iso", "_shift_month", "initial_view"]
