from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.config import Settings
from app.db.session import build_sessionmaker


class DbSessionMiddleware(BaseMiddleware):
    def __init__(self, *, engine: AsyncEngine, settings: Settings) -> None:
        self._sessionmaker = build_sessionmaker(engine)
        self._settings = settings

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with self._sessionmaker() as session:  
            data["session"] = session
            data["settings"] = self._settings
            return await handler(event, data)
