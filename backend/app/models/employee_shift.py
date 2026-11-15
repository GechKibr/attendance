from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, literal_column
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class EmployeeShift(Base):
    """Shift history per employee; periods for one employee cannot overlap."""

    __tablename__ = "employee_shifts"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False
    )
    shift_id: Mapped[int] = mapped_column(
        ForeignKey("shifts.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    from_date: Mapped[date] = mapped_column(Date, nullable=False)
    to_date: Mapped[date | None] = mapped_column(Date)  # NULL = open-ended

    employee: Mapped["Employee"] = relationship(back_populates="shift_assignments")
    shift: Mapped["Shift"] = relationship(back_populates="assignments")

    __table_args__ = (
        CheckConstraint("to_date IS NULL OR to_date >= from_date", name="dates_valid"),
        # requires: CREATE EXTENSION IF NOT EXISTS btree_gist;
        ExcludeConstraint(
            ("employee_id", "="),
            (literal_column("daterange(from_date, to_date, '[]')"), "&&"),
            using="gist",
            name="ex_employee_shifts_no_overlap",
        ),
        Index("ix_employee_shifts_employee_from", "employee_id", "from_date"),
    )
