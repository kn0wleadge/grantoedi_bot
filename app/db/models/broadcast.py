from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Broadcast(Base):
    __tablename__ = "broadcasts"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_by_user_id: Mapped[int] = mapped_column(BigInteger, index=True)

    category: Mapped[str] = mapped_column(String(32))  # сейчас только "all"
    status: Mapped[str] = mapped_column(String(16))    # draft/queued/sending/sent/canceled

    scheduled_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    enqueued_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    items_count: Mapped[int] = mapped_column(Integer, default=0)
    target_users_count: Mapped[int] = mapped_column(Integer, default=0)
    delivered_users_count: Mapped[int] = mapped_column(Integer, default=0)

    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    items: Mapped[list["BroadcastItem"]] = relationship(back_populates="broadcast")


class BroadcastItem(Base):
    __tablename__ = "broadcast_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    broadcast_id: Mapped[int] = mapped_column(ForeignKey("broadcasts.id", ondelete="CASCADE"), index=True)

    source_chat_id: Mapped[int] = mapped_column(BigInteger)
    source_message_id: Mapped[int] = mapped_column(Integer)
    sort_order: Mapped[int] = mapped_column(Integer)

    broadcast: Mapped["Broadcast"] = relationship(back_populates="items")


class BroadcastDelivery(Base):
    __tablename__ = "broadcast_deliveries"
    __table_args__ = (
        UniqueConstraint("broadcast_id", "broadcast_item_id", "tg_user_id", name="uq_broadcast_delivery"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    broadcast_id: Mapped[int] = mapped_column(ForeignKey("broadcasts.id", ondelete="CASCADE"), index=True)
    broadcast_item_id: Mapped[int] = mapped_column(ForeignKey("broadcast_items.id", ondelete="CASCADE"), index=True)

    tg_user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    delivered_message_id: Mapped[int] = mapped_column(Integer)

    delivered_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    deleted_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
