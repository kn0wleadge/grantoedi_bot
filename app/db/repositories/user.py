from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import TgUser


class UserRepository:
    async def upsert_from_telegram(
        self,
        session: AsyncSession,
        *,
        tg_user_id: int,
        username: str | None,
        first_name: str | None,
        last_name: str | None,
    ) -> TgUser:
        user = await session.get(TgUser, tg_user_id)
        if user:
            user.username = username
            user.first_name = first_name
            user.last_name = last_name
            return user

        user = TgUser(
            tg_user_id=tg_user_id,
            username=username,
            first_name=first_name,
            last_name=last_name,
        )
        session.add(user)
        await session.flush()
        return user

    async def list_all_active_user_ids(self, session: AsyncSession) -> list[int]:
        stmt = select(TgUser.tg_user_id).where(TgUser.is_blocked.is_(False))
        return [row[0] for row in (await session.execute(stmt)).all()]