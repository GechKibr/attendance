
from datetime import date, time

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    String,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Shift(Base):
    __tablename__ = "shifts"

    __table_args__ = (
        CheckConstraint(
            "grace_minutes >= 0",
            name="ck_shift_grace_minutes",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )

    start_time: Mapped[time] = mapped_column(
        Time, nullable=False
    )

    end_time: Mapped[time] = mapped_column(
        Time, nullable=False
    )

    grace_minutes: Mapped[int] = mapped_column(
        Integer, default=15, nullable=False
    )

    # Example: Monday-Friday = [0, 1, 2, 3, 4]
    working_days: Mapped[list[int]] = mapped_column(
        # PostgreSQL integer array
        # If you prefer JSON, use JSON instead.
        __import__("sqlalchemy").ARRAY(Integer),
        default=lambda: [0, 1, 2, 3, 4],
        nullable=False,
    )

    assignments: Mapped[list["EmployeeShift"]] = relationship(
        back_populates="shift",
        cascade="all, delete-orphan",
    )


class EmployeeShift(Base):
    __tablename__ = "employee_shifts"

    __table_args__ = (
        CheckConstraint(
            "to_date IS NULL OR to_date >= from_date",
            name="ck_employee_shift_dates",
        ),
        UniqueConstraint(
            "employee_id",
            "from_date",
            name="uq_employee_shift_start",
        ),
    )

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"),
        primary_key=True,
    )

    shift_id: Mapped[int] = mapped_column(
        ForeignKey("shifts.id", ondelete="RESTRICT"),
        primary_key=True,
    )

    from_date: Mapped[date] = mapped_column(
        Date, primary_key=True, nullable=False
    )

    to_date: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )

    employee: Mapped["Employee"] = relationship(
        back_populates="shift_assignments"
    )

    shift: Mapped["Shift"] = relationship(
        back_populates="assignments"
    )


class Holiday(Base):
    __tablename__ = "holidays"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    holiday_date: Mapped[date] = mapped_column(
        Date, unique=True, nullable=False, index=True
    )

    name: Mapped[str] = mapped_column(
        String(200), nullable=False
    )
