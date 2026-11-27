from datetime import date

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import Sex
from app.models.mixins import TimestampMixin, str_enum


class Employee(TimestampMixin, Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30))

    # Profile photo — stores a path relative to storage_dir; never expose raw path to clients
    profile_photo_path: Mapped[str | None] = mapped_column(String(500))

    # personal / HR details
    sex: Mapped[Sex | None] = mapped_column(str_enum(Sex, "sex"))
    # government ID: sensitive personal data. Unique when present (several NULLs are allowed).
    national_id: Mapped[str | None] = mapped_column(String(30), unique=True)
    # organization the employee came from (transfer / secondment / previous employer)
    incoming_org: Mapped[str | None] = mapped_column(String(200))

    # hashed PIN for the fallback check-in method (never store plain text)
    pin_hash: Mapped[str | None] = mapped_column(String(255))

    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False
    )
    position_id: Mapped[int | None] = mapped_column(
        ForeignKey("positions.id", ondelete="SET NULL"), index=True
    )

    active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    hired_on: Mapped[date | None] = mapped_column(Date)
    terminated_on: Mapped[date | None] = mapped_column(Date)

    department: Mapped["Department"] = relationship(back_populates="employees")
    position: Mapped["Position | None"] = relationship(back_populates="employees")
    user: Mapped["User | None"] = relationship(back_populates="employee", uselist=False)

    shift_assignments: Mapped[list["EmployeeShift"]] = relationship(
        back_populates="employee", cascade="all, delete-orphan", passive_deletes=True
    )
    face_templates: Mapped[list["FaceTemplate"]] = relationship(
        back_populates="employee", cascade="all, delete-orphan", passive_deletes=True
    )
    enrollment_sessions: Mapped[list["EnrollmentSession"]] = relationship(
        back_populates="employee", cascade="all, delete-orphan", passive_deletes=True
    )
    consents: Mapped[list["Consent"]] = relationship(
        back_populates="employee", cascade="all, delete-orphan", passive_deletes=True
    )
    # history tables: never cascade-delete; deactivate the employee instead
    attendance_records: Mapped[list["AttendanceRecord"]] = relationship(
        back_populates="employee"
    )
    leave_requests: Mapped[list["LeaveRequest"]] = relationship(
        back_populates="employee"
    )

    __table_args__ = (
        Index("ix_employees_department_active", "department_id", "active"),
        CheckConstraint(
            "terminated_on IS NULL OR hired_on IS NULL OR terminated_on >= hired_on",
            name="termination_after_hire",
        ),
    )

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    def __repr__(self):
        return f"<Employee(id={self.id}, code={self.employee_code}, name={self.full_name})>"
