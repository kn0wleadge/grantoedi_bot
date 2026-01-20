from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)


def admin_panel_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Панель администратора")]],
        resize_keyboard=True,
        selective=True,
    )


def remove_reply_keyboard() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()


def broadcast_compose_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Готово ✅"), KeyboardButton(text="Отмена ❌")]],
        resize_keyboard=True,
        selective=True,
    )


def admin_panel_inline_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Рассылка пользователям 📣", callback_data="admin:bc")],
            [InlineKeyboardButton(text="Просмотр рассылок 📊", callback_data="admin:view")],
        ]
    )


def broadcast_category_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Все пользователи 👥", callback_data="bc:cat:all")],
            [InlineKeyboardButton(text="Назад ⬅️", callback_data="admin:panel")],
        ]
    )


def broadcast_preview_keyboard(*, has_schedule: bool) -> InlineKeyboardMarkup:
    send_text = "Отправить в очередь ⏳" if has_schedule else "Запустить рассылку 🚀"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Выбрать дату отправки 🗓️", callback_data="bc:schedule")],
            [InlineKeyboardButton(text=send_text, callback_data="bc:enqueue")],
            [InlineKeyboardButton(text="Отмена ❌", callback_data="admin:panel")],
        ]
    )


def broadcasts_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Все рассылки 🗂️", callback_data="bv:list:all:0")],
            [InlineKeyboardButton(text="Все отправленные ✅", callback_data="bv:list:sent:0")],
            [InlineKeyboardButton(text="Рассылки в очереди ⏳", callback_data="bv:list:queued:0")],
            [InlineKeyboardButton(text="Назад ⬅️", callback_data="admin:panel")],
        ]
    )


def broadcasts_item_keyboard(*, flt: str, offset: int, total: int, broadcast_id: int, mode: str) -> InlineKeyboardMarkup:
    # mode: all/sent/queued (определяет набор кнопок действий)
    nav_row = []
    if offset > 0:
        nav_row.append(InlineKeyboardButton(text="⬅️", callback_data=f"bv:list:{flt}:{offset-1}"))
    nav_row.append(InlineKeyboardButton(text=f"{offset+1}/{max(total,1)}", callback_data="noop"))
    if offset + 1 < total:
        nav_row.append(InlineKeyboardButton(text="➡️", callback_data=f"bv:list:{flt}:{offset+1}"))

    actions = []
    if mode == "all":
        actions.append([InlineKeyboardButton(text="Просмотр содержимого 👀", callback_data=f"bv:content:{flt}:{offset}:{broadcast_id}")])
        actions.append([InlineKeyboardButton(text="Удалить из истории 🗑️", callback_data=f"bv:delhist:{flt}:{offset}:{broadcast_id}")])
    elif mode == "sent":
        actions.append([InlineKeyboardButton(text="Просмотр содержимого 👀", callback_data=f"bv:content:{flt}:{offset}:{broadcast_id}")])
        actions.append([InlineKeyboardButton(text="Удалить у пользователей 🧹", callback_data=f"bv:delusers:{flt}:{offset}:{broadcast_id}")])
    elif mode == "queued":
        actions.append([InlineKeyboardButton(text="Изменить время ⏰", callback_data=f"bv:resched:{broadcast_id}")])
        actions.append([InlineKeyboardButton(text="Отправить сейчас 🚀", callback_data=f"bv:sendnow:{broadcast_id}")])
        actions.append([InlineKeyboardButton(text="Просмотр содержимого 👀", callback_data=f"bv:content:{flt}:{offset}:{broadcast_id}")])
        actions.append([InlineKeyboardButton(text="Отменить рассылку ❌", callback_data=f"bv:cancelq:{broadcast_id}")])

    kb = []
    if nav_row:
        kb.append(nav_row)
    kb.extend(actions)
    kb.append([InlineKeyboardButton(text="Назад ⬅️", callback_data="admin:view")])
    return InlineKeyboardMarkup(inline_keyboard=kb)


def broadcast_content_back_keyboard(*, flt: str, offset: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Назад ⬅️", callback_data=f"bv:list:{flt}:{offset}")],
            [InlineKeyboardButton(text="В меню рассылок 📊", callback_data="admin:view")],
        ]
    )