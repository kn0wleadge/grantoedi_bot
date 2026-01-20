from __future__ import annotations

from datetime import date, datetime, time as dtime
from zoneinfo import ZoneInfo

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.repositories.booking import BookingRepository
from app.keyboards.booking import edit_fields_keyboard, finalize_keyboard, time_keyboard
from app.keyboards.calendar import (
    CalendarView,
    build_calendar_keyboard,
    compute_day_availability,
    default_horizon,
)
from app.services.schedule import slots_for_day, filter_past_slots_for_today
from app.services.text import finalize_text, yougile_description
from app.services.yougile import YougileClient, YougileConfig
from app.states.booking import BookingStates
from app.utils.dt import combine_local, now_local, to_local, to_utc
from app.utils.validators import normalize_contact

from app.services.text import (
    finalize_text,
    yougile_description,
    BOOKING_INTRO,
    ASK_NAME,
    ASK_IDEA,
    ASK_CONTACT,
    CONTACT_INVALID,
    PICK_DATE_TITLE,
    PICK_DATE,
    PICK_TIME,
    EDIT_WHAT,
    ENTER_NEW_NAME,
    ENTER_NEW_IDEA,
    ENTER_NEW_CONTACT,
    CONTACT_INVALID_EDIT,
    SLOT_CONFLICT,
    BOOKING_DONE,
    BOOKING_CANCELED,
)


router = Router()
repo = BookingRepository()


def _calendar_view_from_iso(ym: str) -> CalendarView:
    y, m = ym.split("-")
    return CalendarView(year=int(y), month=int(m))


def _shift_month(view: CalendarView, delta: int) -> CalendarView:
    y, m = view.year, view.month
    m += delta
    while m < 1:
        m += 12
        y -= 1
    while m > 12:
        m -= 12
        y += 1
    return CalendarView(year=y, month=m)


async def _month_taken_map_local(session: AsyncSession, view: CalendarView) -> dict[date, set[int]]:
    # Берём брони за текущий месяц одним запросом (по UTC границам месяца, построенным через local->utc).
    month_start_local = datetime(view.year, view.month, 1, 0, 0, 0, tzinfo=ZoneInfo("Europe/Moscow"))
    if view.month == 12:
        month_end_local = datetime(view.year + 1, 1, 1, 0, 0, 0, tzinfo=ZoneInfo("Europe/Moscow"))
    else:
        month_end_local = datetime(view.year, view.month + 1, 1, 0, 0, 0, tzinfo=ZoneInfo("Europe/Moscow"))

    start_utc = to_utc(month_start_local)
    end_utc = to_utc(month_end_local)

    bookings = await repo.get_bookings_between(session, start_utc, end_utc)

    taken: dict[date, set[int]] = {}
    for b in bookings:
        loc = to_local(b.slot_start_utc)
        taken.setdefault(loc.date(), set()).add(loc.hour)
    return taken


async def _send_calendar(cb_or_msg, *, session: AsyncSession, view: CalendarView) -> None:
    min_d, max_d = default_horizon()
    taken_map = await _month_taken_map_local(session, view)

    available_days: dict[date, bool] = {}
    cur = date(view.year, view.month, 1)
    while cur.month == view.month:
        if min_d <= cur <= max_d:
            available_days[cur] = compute_day_availability(
                d=cur,
                taken_hours=taken_map.get(cur, set()),
            )
        cur = cur.fromordinal(cur.toordinal() + 1)

    kb = build_calendar_keyboard(
        view=view,
        available_days=available_days,
        min_date=min_d,
        max_date=max_d,
    )

    text = PICK_DATE
    if isinstance(cb_or_msg, CallbackQuery):
        try:
            await cb_or_msg.message.edit_text(text, reply_markup=kb)
        except TelegramBadRequest:
            await cb_or_msg.message.answer(text, reply_markup=kb)
        await cb_or_msg.answer()
    else:
        await cb_or_msg.answer(text, reply_markup=kb)


@router.callback_query(F.data == "booking:start")
async def booking_start(cb: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(BookingStates.name)
    await cb.message.answer(BOOKING_INTRO)
    await cb.message.answer(ASK_NAME)
    await cb.answer()


@router.message(BookingStates.name)
async def booking_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=message.text.strip())
    await state.set_state(BookingStates.idea)
    await message.answer(ASK_IDEA)


@router.message(BookingStates.idea)
async def booking_idea(message: Message, state: FSMContext) -> None:
    await state.update_data(idea=message.text.strip())
    await state.set_state(BookingStates.contact)
    await message.answer(ASK_CONTACT)


@router.message(BookingStates.contact)
async def booking_contact(message: Message, state: FSMContext, session: AsyncSession) -> None:
    contact = normalize_contact(message.text or "")
    if not contact:
        await message.answer(CONTACT_INVALID)
        return

    await state.update_data(contact=contact)
    await state.set_state(BookingStates.picking_date)

    view = CalendarView(year=now_local().year, month=now_local().month)
    await _send_calendar(message, session=session, view=view)


@router.callback_query(F.data.startswith("cal:"))
async def calendar_any(cb: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    # cal:prev:YYYY-MM / cal:next:YYYY-MM / cal:pick:YYYY-MM-DD
    parts = cb.data.split(":")
    action = parts[1]

    if action in {"prev", "next"}:
        view = _calendar_view_from_iso(parts[2])
        view = _shift_month(view, -1 if action == "prev" else 1)
        await state.set_state(BookingStates.picking_date)
        await _send_calendar(cb, session=session, view=view)
        return

    if action == "pick":
        d = date.fromisoformat(parts[2])
        await state.update_data(picked_date=d.isoformat())
        await state.set_state(BookingStates.picking_time)

        taken_map = await _month_taken_map_local(session, CalendarView(year=d.year, month=d.month))
        taken_hours = taken_map.get(d, set())
        times = filter_past_slots_for_today(d, slots_for_day(d))

        kb = time_keyboard(d=d, times=times, taken_hours=taken_hours)
        await cb.message.edit_text(PICK_TIME, reply_markup=kb)
        await cb.answer()
        return

    await cb.answer()


@router.callback_query(F.data == "time:back")
async def time_back(cb: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    await state.set_state(BookingStates.picking_date)
    view = CalendarView(year=now_local().year, month=now_local().month)
    await _send_calendar(cb, session=session, view=view)


@router.callback_query(F.data.startswith("time:pick:"))
async def time_pick(cb: CallbackQuery, state: FSMContext) -> None:
    # time:pick:YYYY-MM-DD:HH
    _, _, d_iso, hh = cb.data.split(":")
    d = date.fromisoformat(d_iso)
    hour = int(hh)

    dt_local = combine_local(d, dtime(hour=hour, minute=0))
    dt_utc = to_utc(dt_local)

    await state.update_data(slot_start_utc=dt_utc.isoformat())
    await state.set_state(BookingStates.finalizing)

    data = await state.get_data()
    text = finalize_text(
        name=data["name"],
        idea=data["idea"],
        contact=data["contact"],
        slot_start_utc=datetime.fromisoformat(data["slot_start_utc"]),
    )
    await cb.message.edit_text(text, reply_markup=finalize_keyboard())
    await cb.answer()


@router.callback_query(F.data == "final:restart")
async def final_restart(cb: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(BookingStates.name)
    await cb.message.edit_text("Как к вам можно обращаться?")
    await cb.answer()


@router.callback_query(F.data == "final:edit")
async def final_edit(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(BookingStates.editing_choose_field)
    await cb.message.edit_text(EDIT_WHAT, reply_markup=edit_fields_keyboard())
    await cb.answer()


@router.callback_query(F.data == "edit:back")
async def edit_back(cb: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    await state.set_state(BookingStates.finalizing)
    text = finalize_text(
        name=data["name"],
        idea=data["idea"],
        contact=data["contact"],
        slot_start_utc=datetime.fromisoformat(data["slot_start_utc"]),
    )
    await cb.message.edit_text(text, reply_markup=finalize_keyboard())
    await cb.answer()


@router.callback_query(F.data.startswith("edit:field:"))
async def edit_field(cb: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    field = cb.data.split(":")[-1]

    if field == "name":
        await state.set_state(BookingStates.editing_name)
        await cb.message.edit_text(ENTER_NEW_NAME)
        await cb.answer()
        return

    if field == "idea":
        await state.set_state(BookingStates.editing_idea)
        await cb.message.edit_text(ENTER_NEW_IDEA)
        await cb.answer()
        return

    if field == "contact":
        await state.set_state(BookingStates.editing_contact)
        await cb.message.edit_text(ENTER_NEW_CONTACT)
        await cb.answer()
        return

    if field == "slot":
        await state.set_state(BookingStates.picking_date)
        view = CalendarView(year=now_local().year, month=now_local().month)
        await _send_calendar(cb, session=session, view=view)
        return

    await cb.answer()


@router.message(BookingStates.editing_name)
async def editing_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=message.text.strip())
    data = await state.get_data()
    await state.set_state(BookingStates.finalizing)
    text = finalize_text(
        name=data["name"],
        idea=data["idea"],
        contact=data["contact"],
        slot_start_utc=datetime.fromisoformat(data["slot_start_utc"]),
    )
    await message.answer(text, reply_markup=finalize_keyboard())


@router.message(BookingStates.editing_idea)
async def editing_idea(message: Message, state: FSMContext) -> None:
    await state.update_data(idea=message.text.strip())
    data = await state.get_data()
    await state.set_state(BookingStates.finalizing)
    text = finalize_text(
        name=data["name"],
        idea=data["idea"],
        contact=data["contact"],
        slot_start_utc=datetime.fromisoformat(data["slot_start_utc"]),
    )
    await message.answer(text, reply_markup=finalize_keyboard())


@router.message(BookingStates.editing_contact)
async def editing_contact(message: Message, state: FSMContext) -> None:
    contact = normalize_contact(message.text or "")
    if not contact:
        await message.answer(CONTACT_INVALID_EDIT)
        return

    await state.update_data(contact=contact)
    data = await state.get_data()
    await state.set_state(BookingStates.finalizing)
    text = finalize_text(
        name=data["name"],
        idea=data["idea"],
        contact=data["contact"],
        slot_start_utc=datetime.fromisoformat(data["slot_start_utc"]),
    )
    await message.answer(text, reply_markup=finalize_keyboard())


@router.callback_query(F.data == "final:confirm")
async def final_confirm(cb: CallbackQuery, state: FSMContext, session: AsyncSession, settings: Settings) -> None:
    data = await state.get_data()
    slot_start_utc = datetime.fromisoformat(data["slot_start_utc"])
    slot_local = to_local(slot_start_utc)

    try:
        async with session.begin():
            booking = await repo.create_booking(
                session,
                tg_user_id=cb.from_user.id,
                tg_username=cb.from_user.username,
                name=data["name"],
                idea=data["idea"],
                contact=data["contact"],
                slot_start_utc=slot_start_utc,
            )

            # Текст заявки (можно использовать finalize_text, либо yougile_description)
            text = (
                "🆕 Новая заявка на консультацию\n\n"
                f"👤 Имя: {data['name']}\n"
                f"💡 Запрос: {data['idea']}\n"
                f"📞 Контакт: {data['contact']}\n"
                f"🕒 Время (МСК): {slot_local:%d.%m.%Y %H:%M}\n\n"
                f"🆔 TG User ID: {cb.from_user.id}\n"
                f"🔗 Username: @{cb.from_user.username}" if cb.from_user.username else f"🆔 TG User ID: {cb.from_user.id}"
            )

            # Отправляем в группу
            await cb.bot.send_message(chat_id=settings.tg_group_id, text=text)

            # Если хочешь — можно сохранить факт отправки в поле,
            # например booking.yougile_task_id = "sent_to_tg" (если поле есть)
            # booking.yougile_task_id = "sent_to_tg"

    except IntegrityError:
        await cb.message.edit_text(SLOT_CONFLICT, reply_markup=None)
        await state.set_state(BookingStates.picking_date)
        await cb.answer()
        return

    await cb.message.edit_text(BOOKING_DONE, reply_markup=None)
    await state.clear()
    await cb.answer()


@router.callback_query(F.data == "booking:cancel")
async def booking_cancel(cb: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await cb.message.edit_text(BOOKING_CANCELED)
    await cb.answer()


@router.callback_query(F.data == "noop")
async def noop(cb: CallbackQuery) -> None:
    await cb.answer()
