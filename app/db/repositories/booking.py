from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ConsultationBooking


class BookingRepository:
    async def get_bookings_between(
        self,
        session: AsyncSession,
        start_utc: datetime,
        end_utc: datetime,
    ) -> list[ConsultationBooking]:
        stmt = (
            select(ConsultationBooking)
            .where(ConsultationBooking.slot_start_utc >= start_utc)
            .where(ConsultationBooking.slot_start_utc < end_utc)
        )
        return list((await session.execute(stmt)).scalars().all())

    async def create_booking(
        self,
        session: AsyncSession,
        *,
        tg_user_id: int,
        tg_username: str | None,
        name: str,
        idea: str,
        contact: str,
        slot_start_utc: datetime,
    ) -> ConsultationBooking:
        booking = ConsultationBooking(
            tg_user_id=tg_user_id,
            tg_username=tg_username,
            name=name,
            idea=idea,
            contact=contact,
            slot_start_utc=slot_start_utc,
        )
        session.add(booking)
        await session.flush()
        return booking
