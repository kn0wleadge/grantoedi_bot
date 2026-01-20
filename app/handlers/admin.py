from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.repositories.broadcast import BroadcastRepository
from app.db.repositories.user import UserRepository
from app.keyboards.admin import (
    admin_panel_inline_keyboard,
    broadcast_category_keyboard,
    broadcast_compose_reply_keyboard,
    remove_reply_keyboard,
    broadcast_preview_keyboard,
    broadcasts_menu_keyboard,
    broadcasts_item_keyboard,
    broadcast_content_back_keyboard
)
from app.keyboards.schedule_calendar import build_schedule_calendar_keyboard, initial_view, view_from_iso, _shift_month
from app.services.text import (
    ADMIN_PANEL_TITLE,
    BROADCAST_CHOOSE_CATEGORY,
    BROADCAST_COMPOSE_INSTRUCTION,
    BROADCAST_ADDED,
    BROADCAST_EMPTY,
    BROADCAST_PREVIEW_TITLE,
    BROADCAST_INFO_TEMPLATE,
    BROADCAST_PICK_DATE,
    BROADCAST_ASK_TIME,
    BROADCAST_SCHEDULE_SET,
    BROADCAST_ENQUEUED,
    BROADCAST_ENQUEUED_NOW,
    BROADCASTS_STATS,
    BROADCAST_VIEW_EMPTY,
    BROADCAST_CANCELED
)
from app.states.admin_broadcast import AdminBroadcastStates
from app.utils.dt import TZ, combine_local, to_utc, to_local
from app.utils.validators import parse_time_hhmm

router = Router()
logger = logging.getLogger(__name__)

broadcast_repo = BroadcastRepository()
user_repo = UserRepository()


def _is_admin(user_id: int, settings: Settings) -> bool:
    return user_id in settings.admin_ids


def _category_label(cat: str) -> str:
    return "Все пользователи 👥" if cat == "all" else cat


async def _send_panel(message: Message) -> None:
    await message.answer(ADMIN_PANEL_TITLE, reply_markup=admin_panel_inline_keyboard())


async def _edit_panel(cb: CallbackQuery) -> None:
    await cb.message.edit_text(ADMIN_PANEL_TITLE, reply_markup=admin_panel_inline_keyboard())
    await cb.answer()


async def _show_preview(message_or_cb, *, session: AsyncSession, broadcast_id: int) -> None:
    b = await broadcast_repo.get(session, broadcast_id=broadcast_id)
    if not b:
        return

    items = await broadcast_repo.get_items(session, broadcast_id=broadcast_id)
    when = "Моментально 🚀" if not b.scheduled_at_utc else f"{to_local(b.scheduled_at_utc):%Y-%m-%d %H:%M} (МСК)"
    info = BROADCAST_INFO_TEMPLATE.format(category=_category_label(b.category), items=len(items), when=when)

    # предпросмотр: копируем исходные сообщения админа обратно ему
    if isinstance(message_or_cb, CallbackQuery):
        chat_id = message_or_cb.from_user.id
        bot = message_or_cb.bot
    else:
        chat_id = message_or_cb.from_user.id
        bot = message_or_cb.bot

    await bot.send_message(chat_id, BROADCAST_PREVIEW_TITLE)

    for it in items:
        await bot.copy_message(chat_id=chat_id, from_chat_id=it.source_chat_id, message_id=it.source_message_id)
        await asyncio.sleep(0.05)

    kb = broadcast_preview_keyboard(has_schedule=bool(b.scheduled_at_utc))
    await bot.send_message(chat_id, info, reply_markup=kb)


@router.message(F.text == "Панель администратора")
async def admin_panel_entry(message: Message, settings: Settings) -> None:
    if not _is_admin(message.from_user.id, settings):
        return
    await _send_panel(message)


@router.callback_query(F.data == "admin:panel")
async def admin_panel_cb(cb: CallbackQuery, settings: Settings) -> None:
    if not _is_admin(cb.from_user.id, settings):
        await cb.answer()
        return
    await _edit_panel(cb)


@router.callback_query(F.data == "admin:bc")
async def admin_broadcast_start(cb: CallbackQuery, settings: Settings) -> None:
    if not _is_admin(cb.from_user.id, settings):
        await cb.answer()
        return
    await cb.message.edit_text(BROADCAST_CHOOSE_CATEGORY, reply_markup=broadcast_category_keyboard())
    await cb.answer()


@router.callback_query(F.data.startswith("bc:cat:"))
async def broadcast_choose_category(cb: CallbackQuery, state, session: AsyncSession, settings: Settings) -> None:
    if not _is_admin(cb.from_user.id, settings):
        await cb.answer()
        return

    cat = cb.data.split(":")[-1]  # all
    async with session.begin():
        b = await broadcast_repo.create_draft(session, created_by_user_id=cb.from_user.id, category=cat)

    await state.clear()
    await state.update_data(broadcast_id=b.id)
    await state.set_state(AdminBroadcastStates.composing)

    await cb.message.answer(BROADCAST_COMPOSE_INSTRUCTION, reply_markup=broadcast_compose_reply_keyboard())
    await cb.answer()


@router.message(AdminBroadcastStates.composing, F.text == "Отмена ❌")
async def broadcast_compose_cancel(message: Message, state, session: AsyncSession, settings: Settings) -> None:
    if not _is_admin(message.from_user.id, settings):
        return
    data = await state.get_data()
    bid = data.get("broadcast_id")

    if bid:
        async with session.begin():
            await broadcast_repo.soft_delete(session, broadcast_id=int(bid))

    await state.clear()
    await message.answer(BROADCAST_CANCELED, reply_markup=remove_reply_keyboard())
    await _send_panel(message)


@router.message(AdminBroadcastStates.composing, F.text == "Готово ✅")
async def broadcast_compose_done(message: Message, state, session: AsyncSession, settings: Settings) -> None:
    if not _is_admin(message.from_user.id, settings):
        return

    data = await state.get_data()
    bid = int(data["broadcast_id"])

    items = await broadcast_repo.get_items(session, broadcast_id=bid)
    if not items:
        await message.answer(BROADCAST_EMPTY)
        return

    await message.answer("Готово ✅ Формируем предпросмотр…", reply_markup=remove_reply_keyboard())
    await state.set_state(AdminBroadcastStates.preview)

    await _show_preview(message, session=session, broadcast_id=bid)


@router.message(AdminBroadcastStates.composing)
async def broadcast_compose_collect_any(message: Message, state, session: AsyncSession, settings: Settings) -> None:
    if not _is_admin(message.from_user.id, settings):
        return

    # Сохраняем исходное сообщение админа: дальше будем copy_message (сохраняет формат/медиа)
    data = await state.get_data()
    bid = int(data["broadcast_id"])

    # Поддержка: текст/фото/видео/документ — через copy_message достаточно сохранить message_id
    if not (message.text or message.photo or message.video or message.document):
        await message.answer("Этот тип пока не поддерживается 😕\nПоддерживаются: текст, фото, видео, документ.")
        return

    async with session.begin():
        await broadcast_repo.add_item(
            session,
            broadcast_id=bid,
            source_chat_id=message.chat.id,
            source_message_id=message.message_id,
        )

    await message.answer(BROADCAST_ADDED)


@router.callback_query(F.data == "bc:schedule")
async def broadcast_schedule(cb: CallbackQuery, state, settings: Settings) -> None:
    if not _is_admin(cb.from_user.id, settings):
        await cb.answer()
        return
    await state.set_state(AdminBroadcastStates.picking_date)
    await cb.message.edit_text(BROADCAST_PICK_DATE, reply_markup=build_schedule_calendar_keyboard(view=initial_view()))
    await cb.answer()


@router.callback_query(AdminBroadcastStates.picking_date, F.data.startswith("scal:"))
async def schedule_calendar_any(cb: CallbackQuery, state, session: AsyncSession, settings: Settings) -> None:
    if not _is_admin(cb.from_user.id, settings):
        await cb.answer()
        return

    parts = cb.data.split(":")
    action = parts[1]

    if action in {"prev", "next"}:
        view = view_from_iso(parts[2])
        view = _shift_month(view, -1 if action == "prev" else 1)
        await cb.message.edit_text(BROADCAST_PICK_DATE, reply_markup=build_schedule_calendar_keyboard(view=view))
        await cb.answer()
        return

    if action == "cancel":
        await state.set_state(AdminBroadcastStates.preview)
        await cb.message.edit_text("Возврат к предпросмотру ↩️", reply_markup=None)
        await cb.answer()
        return

    if action == "pick":
        d_iso = parts[2]
        await state.update_data(schedule_date=d_iso)
        await state.set_state(AdminBroadcastStates.picking_time)
        await cb.message.answer(BROADCAST_ASK_TIME)
        await cb.answer()
        return

    await cb.answer()


@router.message(AdminBroadcastStates.picking_time)
async def schedule_time_input(message: Message, state, session: AsyncSession, settings: Settings) -> None:
    if not _is_admin(message.from_user.id, settings):
        return

    t = parse_time_hhmm(message.text or "")
    if not t:
        await message.answer("Неверный формат времени ⚠️\n" + BROADCAST_ASK_TIME)
        return

    data = await state.get_data()
    bid = int(data["broadcast_id"])
    d_iso = data["schedule_date"]
    yyyy, mm, dd = map(int, d_iso.split("-"))

    dt_local = datetime(yyyy, mm, dd, t.hour, t.minute, tzinfo=TZ)
    dt_utc = to_utc(dt_local)

    async with session.begin():
        await broadcast_repo.set_schedule(session, broadcast_id=bid, scheduled_at_utc=dt_utc)

    await message.answer(BROADCAST_SCHEDULE_SET)
    await state.set_state(AdminBroadcastStates.preview)

    await _show_preview(message, session=session, broadcast_id=bid)


@router.callback_query(F.data == "bc:enqueue")
async def broadcast_enqueue(cb: CallbackQuery, state, session: AsyncSession, settings: Settings) -> None:
    if not _is_admin(cb.from_user.id, settings):
        await cb.answer()
        return

    data = await state.get_data()
    bid = int(data["broadcast_id"])

    async with session.begin():
        b = await broadcast_repo.get(session, broadcast_id=bid)
        if not b:
            await cb.answer()
            return


        scheduled = b.scheduled_at_utc or datetime.now(timezone.utc)

        await broadcast_repo.enqueue(session, broadcast_id=bid, scheduled_at_utc=scheduled)

        was_scheduled = b.scheduled_at_utc is not None  

    await state.clear()

    await cb.message.answer(BROADCAST_ENQUEUED if was_scheduled else BROADCAST_ENQUEUED_NOW)
    await _edit_panel(cb)


@router.callback_query(F.data == "admin:view")
async def broadcasts_view_menu(cb: CallbackQuery, session: AsyncSession, settings: Settings) -> None:
    if not _is_admin(cb.from_user.id, settings):
        await cb.answer()
        return
    c = await broadcast_repo.counts(session)
    text = BROADCASTS_STATS.format(**c)
    await cb.message.edit_text(text, reply_markup=broadcasts_menu_keyboard())
    await cb.answer()


@router.callback_query(F.data.startswith("bv:list:"))
async def broadcasts_list(cb: CallbackQuery, session: AsyncSession, settings: Settings) -> None:
    if not _is_admin(cb.from_user.id, settings):
        await cb.answer()
        return

    _, _, flt, offset_str = cb.data.split(":")
    offset = int(offset_str)

    items, total = await broadcast_repo.list_by_filter(session, flt=flt, offset=offset, limit=1)
    if not items:
        await cb.message.edit_text(BROADCAST_VIEW_EMPTY, reply_markup=broadcasts_menu_keyboard())
        await cb.answer()
        return

    b = items[0]
    when = "—"
    if b.scheduled_at_utc:
        when = f"{to_local(b.scheduled_at_utc):%Y-%m-%d %H:%M} (МСК)"

    status_map = {
        "draft": "Черновик 📝",
        "queued": "В очереди ⏳",
        "sending": "Отправляется 🚚",
        "sent": "Отправлено ✅",
        "canceled": "Отменено ❌",
    }
    text = (
        f"<b>Рассылка #{b.id} 📣</b>\n"
        f"Статус: <b>{status_map.get(b.status, b.status)}</b>\n"
        f"Категория: <b>{_category_label(b.category)}</b>\n"
        f"Сообщений: <b>{b.items_count}</b>\n"
        f"Кому: <b>{b.target_users_count}</b>\n"
        f"Доставлено: <b>{b.delivered_users_count}</b>\n"
        f"Время: <b>{when}</b>\n"
    )

    mode = "all" if flt == "all" else ("sent" if flt == "sent" else "queued")
    await cb.message.edit_text(
        text,
        reply_markup=broadcasts_item_keyboard(flt=flt, offset=offset, total=total, broadcast_id=b.id, mode=mode),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("bv:content:"))
async def broadcasts_content(cb: CallbackQuery, session: AsyncSession, settings: Settings) -> None:
    if not _is_admin(cb.from_user.id, settings):
        await cb.answer()
        return

    _, _, flt, offset_str, bid_str = cb.data.split(":")
    offset = int(offset_str)
    bid = int(bid_str)

    items = await broadcast_repo.get_items(session, broadcast_id=bid)

    await cb.message.answer(f"Содержимое рассылки #{bid} 👀")
    for it in items:
        await cb.bot.copy_message(
            chat_id=cb.from_user.id,
            from_chat_id=it.source_chat_id,
            message_id=it.source_message_id,
        )
        await asyncio.sleep(0.05)

    await cb.message.answer(
        "Готово ✅\nВернуться к просмотру?",
        reply_markup=broadcast_content_back_keyboard(flt=flt, offset=offset),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("bv:delhist:"))
async def broadcasts_delete_history(cb: CallbackQuery, session: AsyncSession, settings: Settings) -> None:
    if not _is_admin(cb.from_user.id, settings):
        await cb.answer()
        return
    _, _, flt, offset_str, bid_str = cb.data.split(":")
    bid = int(bid_str)
    async with session.begin():
        await broadcast_repo.soft_delete(session, broadcast_id=bid)
    await cb.answer("Удалено 🗑️")
    # перерисуем текущий список
    await broadcasts_list(cb, session=session, settings=settings)


@router.callback_query(F.data.startswith("bv:cancelq:"))
async def broadcasts_cancel_queue(cb: CallbackQuery, session: AsyncSession, settings: Settings) -> None:
    if not _is_admin(cb.from_user.id, settings):
        await cb.answer()
        return
    bid = int(cb.data.split(":")[-1])
    async with session.begin():
        await broadcast_repo.cancel(session, broadcast_id=bid)
    await cb.answer("Отменено ❌")
    await broadcasts_view_menu(cb, session=session, settings=settings)


@router.callback_query(F.data.startswith("bv:sendnow:"))
async def broadcasts_send_now(cb: CallbackQuery, session: AsyncSession, settings: Settings) -> None:
    if not _is_admin(cb.from_user.id, settings):
        await cb.answer()
        return
    bid = int(cb.data.split(":")[-1])
    async with session.begin():
        await broadcast_repo.enqueue(session, broadcast_id=bid, scheduled_at_utc=datetime.now(timezone.utc))
    await cb.answer("Поставлено на отправку 🚀")
    await broadcasts_view_menu(cb, session=session, settings=settings)


@router.callback_query(F.data.startswith("bv:resched:"))
async def broadcasts_reschedule(cb: CallbackQuery, state, settings: Settings) -> None:
    if not _is_admin(cb.from_user.id, settings):
        await cb.answer()
        return
    bid = int(cb.data.split(":")[-1])
    await state.clear()
    await state.update_data(broadcast_id=bid)
    await state.set_state(AdminBroadcastStates.picking_date)
    await cb.message.edit_text(BROADCAST_PICK_DATE, reply_markup=build_schedule_calendar_keyboard(view=initial_view()))
    await cb.answer()


@router.callback_query(F.data.startswith("bv:delusers:"))
async def broadcasts_delete_for_users(cb: CallbackQuery, session: AsyncSession, settings: Settings) -> None:
    if not _is_admin(cb.from_user.id, settings):
        await cb.answer()
        return

    _, _, flt, offset_str, bid_str = cb.data.split(":")
    bid = int(bid_str)

    deliveries = await broadcast_repo.list_deliveries(session, broadcast_id=bid)
    deleted = 0

    for d in deliveries:
        try:
            await cb.bot.delete_message(chat_id=d.tg_user_id, message_id=d.delivered_message_id)
            deleted += 1
            await asyncio.sleep(0.05)
        except Exception:
            # не усложняем: просто пропускаем (пользователь мог удалить чат/заблокировать/сообщение уже удалено)
            continue

    await cb.message.answer(f"Удаление завершено 🧹\nУдалено сообщений: <b>{deleted}</b>")
    await cb.answer()
