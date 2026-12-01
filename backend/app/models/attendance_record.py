from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import RecordStatus, SessionType
from app.models.mixins import TimestampMixin, str_enum


class AttendanceRecord(TimestampMixin, Base):
    """One row per employee per work day per session (morning / afternoon).
    A nightly job creates rows for days with no punches (absent/holiday/day_off/on_leave)."""

    __tablename__ = "attendance_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False
    )
    work_date: Mapped[date] = mapped_column(
        Date, nullable=False
    )  # day the shift STARTED
    # morning or afternoon session; NULL kept for legacy / shift-based records
    session_type: Mapped[SessionType | None] = mapped_column(
        str_enum(SessionType, "session_type"), nullable=True
    )
    shift_id: Mapped[int | None] = mapped_column(
        ForeignKey("shifts.id", ondelete="SET NULL")
    )
    leave_request_id: Mapped[int | None] = mapped_column(
        ForeignKey("leave_requests.id", ondelete="SET NULL")
    )

    check_in: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    check_out: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[RecordStatus] = mapped_column(
        str_enum(RecordStatus, "record_status"),
        default=RecordStatus.ON_TIME,
        nullable=False,
    )
    late_minutes: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    early_leave_minutes: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    worked_minutes: Mapped[int | None] = mapped_column(Integer)
    overtime_minutes: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    check_in_score: Mapped[float | None] = mapped_column(Float)
    check_out_score: Mapped[float | None] = mapped_column(Float)
    notes: Mapped[str | None] = mapped_column(String(500))

    employee: Mapped["Employee"] = relationship(back_populates="attendance_records")
    shift: Mapped["Shift | None"] = relationship()
    leave_request: Mapped["LeaveRequest | None"] = relationship()
    corrections: Mapped[list["AttendanceCorrection"]] = relationship(
        back_populates="record", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        # Legacy constraint kept via name; replaced below by composite unique
        UniqueConstraint(
            "employee_id",
            "work_date",
            "session_type",
            name="employee_work_date_session",
        ),
        CheckConstraint(
            "check_out IS NULL OR check_in IS NULL OR check_out > check_in",
            name="out_after_in",
        ),
        CheckConstraint(
            "late_minutes >= 0 AND early_leave_minutes >= 0 AND overtime_minutes >= 0",
            name="minutes_nonneg",
        ),
        Index("ix_attendance_records_date_status", "work_date", "status"),
    )
