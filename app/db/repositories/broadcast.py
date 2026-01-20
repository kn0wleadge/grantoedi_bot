from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Broadcast, BroadcastItem, BroadcastDelivery


class BroadcastRepository:
    async def create_draft(self, session: AsyncSession, *, created_by_user_id: int, category: str) -> Broadcast:
        b = Broadcast(
            created_by_user_id=created_by_user_id,
            category=category,
            status="draft",
        )
        session.add(b)
        await session.flush()
        return b

    async def add_item(self, session: AsyncSession, *, broadcast_id: int, source_chat_id: int, source_message_id: int) -> BroadcastItem:
        # следующий order
        stmt = select(func.coalesce(func.max(BroadcastItem.sort_order), 0)).where(BroadcastItem.broadcast_id == broadcast_id)
        max_order = (await session.execute(stmt)).scalar_one()
        item = BroadcastItem(
            broadcast_id=broadcast_id,
            source_chat_id=source_chat_id,
            source_message_id=source_message_id,
            sort_order=int(max_order) + 1,
        )
        session.add(item)

        await session.execute(
            update(Broadcast)
            .where(Broadcast.id == broadcast_id)
            .values(items_count=Broadcast.items_count + 1)
        )

        await session.flush()
        return item

    async def get_items(self, session: AsyncSession, *, broadcast_id: int) -> list[BroadcastItem]:
        stmt = (
            select(BroadcastItem)
            .where(BroadcastItem.broadcast_id == broadcast_id)
            .order_by(BroadcastItem.sort_order.asc())
        )
        return list((await session.execute(stmt)).scalars().all())

    async def set_schedule(self, session: AsyncSession, *, broadcast_id: int, scheduled_at_utc: datetime | None) -> None:
        await session.execute(
            update(Broadcast)
            .where(Broadcast.id == broadcast_id)
            .values(scheduled_at_utc=scheduled_at_utc)
        )

    async def enqueue(self, session: AsyncSession, *, broadcast_id: int, scheduled_at_utc: datetime) -> None:
        await session.execute(
            update(Broadcast)
            .where(Broadcast.id == broadcast_id)
            .values(
                status="queued",
                scheduled_at_utc=scheduled_at_utc,
                enqueued_at_utc=datetime.now(timezone.utc),
            )
        )

    async def cancel(self, session: AsyncSession, *, broadcast_id: int) -> None:
        await session.execute(
            update(Broadcast)
            .where(Broadcast.id == broadcast_id)
            .values(status="canceled")
        )

    async def soft_delete(self, session: AsyncSession, *, broadcast_id: int) -> None:
        await session.execute(
            update(Broadcast)
            .where(Broadcast.id == broadcast_id)
            .values(is_deleted=True)
        )

    async def counts(self, session: AsyncSession) -> dict[str, int]:
        total = (await session.execute(select(func.count()).select_from(Broadcast).where(Broadcast.is_deleted.is_(False)))).scalar_one()
        queued = (await session.execute(select(func.count()).select_from(Broadcast).where(Broadcast.is_deleted.is_(False), Broadcast.status == "queued"))).scalar_one()
        sent = (await session.execute(select(func.count()).select_from(Broadcast).where(Broadcast.is_deleted.is_(False), Broadcast.status == "sent"))).scalar_one()
        return {"total": int(total), "queued": int(queued), "sent": int(sent)}

    async def list_by_filter(self, session: AsyncSession, *, flt: str, offset: int, limit: int = 1) -> tuple[list[Broadcast], int]:
        base = select(Broadcast).where(Broadcast.is_deleted.is_(False))

        if flt == "sent":
            base = base.where(Broadcast.status == "sent")
        elif flt == "queued":
            base = base.where(Broadcast.status == "queued")

        count_stmt = select(func.count()).select_from(base.subquery())
        total = int((await session.execute(count_stmt)).scalar_one())

        stmt = base.order_by(Broadcast.created_at_utc.desc()).offset(offset).limit(limit)
        items = list((await session.execute(stmt)).scalars().all())
        return items, total

    async def get(self, session: AsyncSession, *, broadcast_id: int) -> Broadcast | None:
        return await session.get(Broadcast, broadcast_id)

    async def due_broadcasts(self, session: AsyncSession, *, now_utc: datetime, limit: int = 5) -> list[Broadcast]:
        stmt = (
            select(Broadcast)
            .where(
                Broadcast.is_deleted.is_(False),
                Broadcast.status == "queued",
                Broadcast.scheduled_at_utc.is_not(None),
                Broadcast.scheduled_at_utc <= now_utc,
            )
            .order_by(Broadcast.scheduled_at_utc.asc())
            .limit(limit)
        )
        return list((await session.execute(stmt)).scalars().all())

    async def mark_sending(self, session: AsyncSession, *, broadcast_id: int) -> None:
        await session.execute(
            update(Broadcast)
            .where(Broadcast.id == broadcast_id, Broadcast.status == "queued")
            .values(status="sending", started_at_utc=func.now())
        )

    async def mark_sent(
    self,
    session: AsyncSession,
    *,
    broadcast_id: int,
    target_users: int,
    delivered_users: int,
) -> None:
        await session.execute(
            update(Broadcast)
            .where(Broadcast.id == broadcast_id)
            .values(
                status="sent",
                finished_at_utc=func.now(),
                target_users_count=target_users,
                delivered_users_count=delivered_users,
            )
        )

    async def add_delivery(
        self,
        session: AsyncSession,
        *,
        broadcast_id: int,
        broadcast_item_id: int,
        tg_user_id: int,
        delivered_message_id: int,
    ) -> None:
        d = BroadcastDelivery(
            broadcast_id=broadcast_id,
            broadcast_item_id=broadcast_item_id,
            tg_user_id=tg_user_id,
            delivered_message_id=delivered_message_id,
        )
        session.add(d)
        await session.flush()

    async def list_deliveries(self, session: AsyncSession, *, broadcast_id: int) -> list[BroadcastDelivery]:
        stmt = select(BroadcastDelivery).where(BroadcastDelivery.broadcast_id == broadcast_id)
        return list((await session.execute(stmt)).scalars().all())
