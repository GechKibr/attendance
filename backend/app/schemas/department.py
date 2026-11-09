from sqlalchemy import (
    String,
    ForeignKey,
    UniqueConstraint,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from app.core.database import Base


class Department(Base):

    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    manager_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "employees.id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )

    # Department -> Employees (one-to-many)
    employees: Mapped[list["Employee"]] = relationship(
        back_populates="department",
        foreign_keys="Employee.department_id",
    )

    # Department -> Manager (many-to-one)
    manager: Mapped["Employee | None"] = relationship(
        foreign_keys=[manager_id],
        post_update=True,
    )

    __table_args__ = (
        UniqueConstraint(
            "name",
            name="uq_department_name",
        ),
    )

    def __repr__(self):
        return f"<Department(id={self.id}, name={self.name})>"