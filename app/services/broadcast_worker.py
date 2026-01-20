from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence
from datetime import datetime, timezone

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramNetworkError, TelegramRetryAfter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models.user import TgUser
from app.db.repositories.broadcast import BroadcastRepository
from app.config import load_settings
logger = logging.getLogger(__name__)

broadcast_repo = BroadcastRepository()

async def _notify_admins(
    bot: Bot,
    admin_ids: Sequence[int],
    text: str,
) -> None:
    for admin_id in admin_ids:
        try:
            await bot.send_message(chat_id=admin_id, text=text)
        except Exception:
            logger.exception("Failed to notify admin admin_id=%s", admin_id)

async def _get_target_user_ids(session: AsyncSession) -> list[int]:
    """
    Сейчас поддерживаем только категорию "Все пользователи".
    Берём только тех, кто не заблокирован (is_blocked=False).
    """
    res = await session.execute(
        select(TgUser.tg_user_id).where(TgUser.is_blocked.is_(False))
    )
    return list(res.scalars().all())


async def _process_one_broadcast(
    bot: Bot,
    sessionmaker: async_sessionmaker[AsyncSession],
    *,
    broadcast_id: int,
) -> tuple[int, int]:
    """
    Обработка одной рассылки:
    - Забираем контент (items) и список получателей внутри транзакции, конвертим в примитивы.
    - Отправляем без транзакции.
    - Фиксируем результат в БД отдельной транзакцией.
    """
    # 1) Забираем данные для отправки и конвертируем в примитивы (важно для async + expire)
    async with sessionmaker() as session:
        async with session.begin():
            items = await broadcast_repo.get_items(session, broadcast_id=broadcast_id)

            payloads: list[tuple[int, int]] = [
                (it.source_chat_id, it.source_message_id) for it in items
            ]

            target_user_ids = await _get_target_user_ids(session)

    target_users_count = len(target_user_ids)
    delivered_users_count = 0

    # 2) Отправка (без транзакции)
    for user_id in target_user_ids:
        try:
            for source_chat_id, source_message_id in payloads:
                await bot.copy_message(
                    chat_id=user_id,
                    from_chat_id=source_chat_id,
                    message_id=source_message_id,
                )
                await asyncio.sleep(0.05)

            delivered_users_count += 1

        except TelegramForbiddenError:
            # Пользователь заблокировал бота / запретил сообщения
            async with sessionmaker() as session:
                async with session.begin():
                    await session.execute(
                        select(TgUser).where(TgUser.tg_user_id == user_id).limit(1)
                    )
                    await session.execute(
                        TgUser.__table__.update()
                        .where(TgUser.tg_user_id == user_id)
                        .values(is_blocked=True)
                    )
            continue

        except TelegramRetryAfter as e:
            # Telegram просит подождать (flood control)
            await asyncio.sleep(float(e.retry_after) + 0.5)
            continue

        except TelegramNetworkError:
            # Сеть может флапать — просто логируем и идём дальше
            logger.exception(
                "Telegram network error while sending broadcast_id=%s to user_id=%s",
                broadcast_id,
                user_id,
            )
            continue

        except Exception:
            logger.exception(
                "Unexpected error while sending broadcast_id=%s to user_id=%s",
                broadcast_id,
                user_id,
            )
            continue

    # 3) Фиксация результата
    async with sessionmaker() as session:
        async with session.begin():
            await broadcast_repo.mark_sent(
                session,
                broadcast_id=broadcast_id,
                target_users=target_users_count,
                delivered_users=delivered_users_count,
            )
    return target_users_count, delivered_users_count


async def run_broadcast_worker(
    bot: Bot,
    sessionmaker: async_sessionmaker[AsyncSession],
    *,
    poll_interval_sec: int = 3,
    batch_size: int = 5,
) -> None:
    """
    Фоновая задача:
    - ищет рассылки со статусом "queued" и временем <= now
    - помечает их "sending"
    - отправляет
    - помечает "sent"
    """
    settings = load_settings()
    admin_ids = settings.admin_ids
    logger.info("Broadcast worker started")

    while True:
        try:
            now_utc = datetime.now(timezone.utc)

            # 1) Забираем due рассылки и сразу помечаем sending в одной транзакции.
            # Важно: begin() ДО любых SELECT, чтобы не ловить autobegin-конфликт.
            async with sessionmaker() as session:
                async with session.begin():
                    due = await broadcast_repo.due_broadcasts(
                        session,
                        now_utc=now_utc,
                        limit=batch_size,
                    )

                    due_ids = [b.id for b in due]

                    for bid in due_ids:
                        await broadcast_repo.mark_sending(session, broadcast_id=bid)

            if not due_ids:
                await asyncio.sleep(poll_interval_sec)
                continue

            # 2) Обрабатываем каждую рассылку отдельно
            for bid in due_ids:
                try:
                    target_cnt, delivered_cnt = await _process_one_broadcast(
                        bot,
                        sessionmaker,
                        broadcast_id=bid,
                    )

                    text = (
                        f"Рассылка завершена ✅\n"
                        f"ID: #{bid}\n"
                        f"Статус: отправлена ✅\n"
                        f"Получателей всего: {target_cnt} 👥\n"
                        f"Доставлено: {delivered_cnt} 📩"
                    )
                    await _notify_admins(bot, admin_ids, text)
                except Exception:
                    logger.exception("Broadcast processing error broadcast_id=%s", bid)
                    # если у вас есть broadcast_repo.mark_failed — можно вызвать тут
                    # но я не добавляю неизвестные вызовы
                    continue

        except Exception:
            logger.exception("Broadcast worker loop error")
            await asyncio.sleep(poll_interval_sec)
