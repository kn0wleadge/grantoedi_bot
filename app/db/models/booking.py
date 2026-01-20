from datetime import datetime

from sqlalchemy import BigInteger, DateTime, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ConsultationBooking(Base):
    __tablename__ = "consultation_bookings"
    __table_args__ = (
        UniqueConstraint("slot_start_utc", name="uq_consultation_slot_start_utc"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tg_user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    tg_username: Mapped[str | None] = mapped_column(String(64), nullable=True)

    name: Mapped[str] = mapped_column(String(128))
    idea: Mapped[str] = mapped_column(Text)
    contact: Mapped[str] = mapped_column(String(256))

    slot_start_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    yougile_task_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    created_at_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
