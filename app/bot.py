from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from sqlalchemy.ext.asyncio import AsyncEngine

from app.config import Settings
from app.middlewares.db import DbSessionMiddleware
from app.handlers import router as main_router


def build_bot(token: str) -> Bot:
    return Bot(
        token=token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


def build_dispatcher(engine: AsyncEngine, settings: Settings) -> Dispatcher:
    dp = Dispatcher()
    dp.update.middleware(DbSessionMiddleware(engine=engine, settings=settings))
    dp.include_router(main_router)
    return dp
