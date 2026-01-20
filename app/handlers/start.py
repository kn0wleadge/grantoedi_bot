import logging
from time import perf_counter

from aiogram import Router
from aiogram.exceptions import TelegramNetworkError
from aiogram.filters import CommandStart
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.repositories.user import UserRepository
from app.keyboards.start import start_keyboard
from app.keyboards.admin import admin_panel_reply_keyboard
from app.services.text import WELCOME_TEXT, ADMIN_HINT

router = Router()
logger = logging.getLogger(__name__)
user_repo = UserRepository()


@router.message(CommandStart())
async def start(message: Message, session: AsyncSession, settings: Settings) -> None:
    t0 = perf_counter()
    logger.info("Start command: user_id=%s username=%s", message.from_user.id, message.from_user.username)

    # 1) upsert пользователя
    t_db0 = perf_counter()
    async with session.begin():
        await user_repo.upsert_from_telegram(
            session,
            tg_user_id=message.from_user.id,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
            last_name=message.from_user.last_name,
        )
    db_ms = (perf_counter() - t_db0) * 1000

    # 2) приветствие — ОДНА попытка (вариант A)
    t_send0 = perf_counter()
    try:
        await message.answer(WELCOME_TEXT, reply_markup=start_keyboard())
        send_ms = (perf_counter() - t_send0) * 1000
        logger.info(
            "/start welcome sent: user_id=%s db_ms=%.1f send_ms=%.1f total_ms=%.1f",
            message.from_user.id,
            db_ms,
            send_ms,
            (perf_counter() - t0) * 1000,
        )
    except TelegramNetworkError:
        send_ms = (perf_counter() - t_send0) * 1000
        logger.exception(
            "/start welcome send failed (no retry): user_id=%s db_ms=%.1f send_ms=%.1f total_ms=%.1f",
            message.from_user.id,
            db_ms,
            send_ms,
            (perf_counter() - t0) * 1000,
        )
        return

    # 3) админское сообщение — тоже без ретраев, чтобы не подвисать
    if message.from_user.id in settings.admin_ids:
        t_admin0 = perf_counter()
        try:
            await message.answer(ADMIN_HINT, reply_markup=admin_panel_reply_keyboard())
            admin_ms = (perf_counter() - t_admin0) * 1000
            logger.info(
                "/start admin hint sent: user_id=%s admin_send_ms=%.1f total_ms=%.1f",
                message.from_user.id,
                admin_ms,
                (perf_counter() - t0) * 1000,
            )
        except TelegramNetworkError:
            admin_ms = (perf_counter() - t_admin0) * 1000
            logger.exception(
                "/start admin hint send failed (no retry): user_id=%s admin_send_ms=%.1f total_ms=%.1f",
                message.from_user.id,
                admin_ms,
                (perf_counter() - t0) * 1000,
            )
