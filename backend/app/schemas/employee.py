from datetime import datetime

from sqlalchemy import (
    String,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    func,
    Integer, 
    LargeBinary,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from app.core.database import Base


class Employee(Base):

    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    employee_code: Mapped[str] = mapped_column(
        String(30),
        unique=True,
        index=True,
        nullable=False,
    )

    first_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    last_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )

    phone: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    department_id: Mapped[int] = mapped_column(
        ForeignKey(
            "departments.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    position_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "positions.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        server_default="true",
    )

    hired_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Employee -> Department
    department: Mapped["Department"] = relationship(
        back_populates="employees",
        foreign_keys=[department_id],
    )

    # Employee -> Position
    position: Mapped["Position | None"] = relationship(
        back_populates="employees",
    )

    # Employee -> User (one-to-one)
    user: Mapped["User | None"] = relationship(
        back_populates="employee",
        uselist=False,
    )

    # Employee -> Departments managed by this employee
    managed_departments: Mapped[list["Department"]] = relationship(
        foreign_keys="Department.manager_id",
        viewonly=True,
    )

    shift_assignments: Mapped[list["EmployeeShift"]] = relationship(
    back_populates="employee",
    cascade="all, delete-orphan",
)

    __table_args__ = (
        Index(
            "ix_employee_department_active",
            "department_id",
            "active",
        ),
    )

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    def __repr__(self):
        return (
            f"<Employee("
            f"id={self.id}, "
            f"code={self.employee_code}, "
            f"name={self.full_name}"
            f")>"
        )







class FaceTemplate(Base):
    __tablename__ = "face_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id"),
        nullable=False,
        unique=True,
    )
    embedding: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
    )


