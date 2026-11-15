from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    Time,
    func,
    literal_column,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import LeaveStatus
from app.models.mixins import str_enum


class LeaveRequest(Base):
    """Full/half-day leave, or an hourly permission (late arrival, early leave)."""

    __tablename__ = "leave_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False
    )
    leave_type_id: Mapped[int] = mapped_column(
        ForeignKey("leave_types.id", ondelete="RESTRICT"), nullable=False
    )

    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[time | None] = mapped_column(Time)  # hourly permissions only
    end_time: Mapped[time | None] = mapped_column(Time)
    days: Mapped[Decimal] = mapped_column(
        Numeric(4, 1), nullable=False
    )  # 0.5 = half day

    reason: Mapped[str | None] = mapped_column(Text)
    status: Mapped[LeaveStatus] = mapped_column(
        str_enum(LeaveStatus, "leave_status"),
        default=LeaveStatus.PENDING,
        nullable=False,
    )
    requested_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    employee: Mapped["Employee"] = relationship(back_populates="leave_requests")
    leave_type: Mapped["LeaveType"] = relationship(back_populates="requests")

    __table_args__ = (
        CheckConstraint("end_date >= start_date", name="dates_valid"),
        CheckConstraint("days > 0", name="days_positive"),
        CheckConstraint(
            "(start_time IS NULL AND end_time IS NULL) OR (start_time IS NOT NULL AND end_time IS NOT NULL)",
            name="times_both_or_none",
        ),
        CheckConstraint(
            "status IN ('pending','cancelled') OR reviewed_at IS NOT NULL",
            name="review_consistent",
        ),
        # two APPROVED full-day leaves for one employee cannot overlap (hourly ones are exempt)
        ExcludeConstraint(
            ("employee_id", "="),
            (literal_column("daterange(start_date, end_date, '[]')"), "&&"),
            where=literal_column("status = 'approved' AND start_time IS NULL"),
            using="gist",
            name="ex_leave_requests_no_overlap",
        ),
        Index(
            "ix_leave_requests_employee_dates", "employee_id", "start_date", "end_date"
        ),
        Index("ix_leave_requests_status", "status"),
    )
