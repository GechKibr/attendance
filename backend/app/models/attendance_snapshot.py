from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class AttendanceSnapshot(Base):
    """Optional photo taken at punch time. File lives on disk/object storage, DB holds the path.
    Only store if the employee gave PUNCH_SNAPSHOT consent; auto-delete after expires_at."""

    __tablename__ = "attendance_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int | None] = mapped_column(
        ForeignKey("attendance_events.id", ondelete="CASCADE"), index=True
    )
    scan_log_id: Mapped[int | None] = mapped_column(
        ForeignKey("scan_logs.id", ondelete="CASCADE"), index=True
    )
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str] = mapped_column(
        String(50), default="image/jpeg", nullable=False
    )
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "event_id IS NOT NULL OR scan_log_id IS NOT NULL", name="has_parent"
        ),
        Index("ix_attendance_snapshots_expires_at", "expires_at"),
    )
