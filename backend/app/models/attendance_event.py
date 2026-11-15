from datetime import datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import EventSource, EventType
from app.models.mixins import str_enum


class AttendanceEvent(Base):
    """Immutable raw punches. Daily records are derived from these."""

    __tablename__ = "attendance_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False
    )
    event_type: Mapped[EventType] = mapped_column(
        str_enum(EventType, "event_type"), nullable=False
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    source: Mapped[EventSource] = mapped_column(
        str_enum(EventSource, "event_source"), default=EventSource.FACE, nullable=False
    )
    device_id: Mapped[int | None] = mapped_column(
        ForeignKey("devices.id", ondelete="SET NULL")
    )
    scan_log_id: Mapped[int | None] = mapped_column(
        ForeignKey("scan_logs.id", ondelete="SET NULL")
    )
    record_id: Mapped[int | None] = mapped_column(
        ForeignKey("attendance_records.id", ondelete="SET NULL"), index=True
    )
    match_score: Mapped[float | None] = mapped_column(Float)
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    # offline-kiosk sync: the kiosk generates a UUID per punch, retries can't duplicate it
    client_event_id: Mapped[str | None] = mapped_column(String(64))
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    employee: Mapped["Employee"] = relationship()
    device: Mapped["Device | None"] = relationship()
    record: Mapped["AttendanceRecord | None"] = relationship()

    __table_args__ = (
        UniqueConstraint("device_id", "client_event_id", name="device_client_event"),
        Index("ix_attendance_events_employee_time", "employee_id", "occurred_at"),
    )
