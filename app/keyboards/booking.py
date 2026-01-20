from __future__ import annotations

from datetime import date, time

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.utils.dt import strike


def time_keyboard(*, d: date, times: list[time], taken_hours: set[int]) -> InlineKeyboardMarkup:
    kb: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []

    for t in times:
        label = f"{t.hour:02d}:00"
        if t.hour in taken_hours:
            btn = InlineKeyboardButton(text=strike(label), callback_data="noop")
        else:
            btn = InlineKeyboardButton(text=label, callback_data=f"time:pick:{d.isoformat()}:{t.hour:02d}")
        row.append(btn)
        if len(row) == 3:
            kb.append(row)
            row = []
    if row:
        kb.append(row)

    kb.append([InlineKeyboardButton(text="Назад к календарю", callback_data="time:back")])
    kb.append([InlineKeyboardButton(text="Отмена", callback_data="booking:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=kb)


def finalize_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Записаться ✅", callback_data="final:confirm")],
            [InlineKeyboardButton(text="Изменить информацию", callback_data="final:edit")],
            [InlineKeyboardButton(text="Заново указать все данные", callback_data="final:restart")],
        ]
    )


def edit_fields_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Имя", callback_data="edit:field:name")],
            [InlineKeyboardButton(text="Описание идеи", callback_data="edit:field:idea")],
            [InlineKeyboardButton(text="Контакт", callback_data="edit:field:contact")],
            [InlineKeyboardButton(text="Дата/время", callback_data="edit:field:slot")],
            [InlineKeyboardButton(text="Назад", callback_data="edit:back")],
        ]
    )
