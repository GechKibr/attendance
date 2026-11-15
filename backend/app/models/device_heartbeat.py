from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class DeviceHeartbeat(Base):
    """Periodic ping from each kiosk. Purge rows older than ~30 days."""

    __tablename__ = "device_heartbeats"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(
        ForeignKey("devices.id", ondelete="CASCADE"), nullable=False
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    ip_address: Mapped[str | None] = mapped_column(String(45))
    cpu_percent: Mapped[float | None] = mapped_column(Float)
    avg_latency_ms: Mapped[int | None] = mapped_column(Integer)
    queued_offline_events: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    clock_skew_seconds: Mapped[float | None] = mapped_column(
        Float
    )  # device clock vs server

    device: Mapped["Device"] = relationship(back_populates="heartbeats")

    __table_args__ = (
        Index("ix_device_heartbeats_device_time", "device_id", "received_at"),
    )
