import asyncio
from contextlib import suppress

from app.bot import build_dispatcher, build_bot
from app.config import load_settings
from app.db.session import init_engine, create_db_schema
from app.logging_config import setup_logging
from app.services.broadcast_worker import run_broadcast_worker
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

async def main() -> None:
    setup_logging()
    settings = load_settings()

    engine = init_engine(settings.database_url)
    sessionmaker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    await create_db_schema(engine) 

    bot = build_bot(settings.bot_token)
    dp = build_dispatcher(engine, settings)

    worker_task = asyncio.create_task(run_broadcast_worker(bot=bot, sessionmaker=sessionmaker))

    try:
        await dp.start_polling(bot)
    finally:
        worker_task.cancel()
        with suppress(asyncio.CancelledError):
            await worker_task
        await bot.session.close()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
