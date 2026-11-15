from datetime import datetime

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin


class Device(TimestampMixin, Base):
    """Kiosk / camera terminal that submits scans."""

    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    location: Mapped[str | None] = mapped_column(String(200))
    api_key_hash: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    app_version: Mapped[str | None] = mapped_column(String(30))
    active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    heartbeats: Mapped[list["DeviceHeartbeat"]] = relationship(
        back_populates="device", cascade="all, delete-orphan", passive_deletes=True
    )
