from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class LeaveType(Base):
    __tablename__ = "leave_types"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False
    )  # ANNUAL, SICK ...
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    is_paid: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    is_hourly: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    requires_approval: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    annual_allowance_days: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 1)
    )  # NULL = unlimited
    active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )

    requests: Mapped[list["LeaveRequest"]] = relationship(back_populates="leave_type")

    __table_args__ = (
        CheckConstraint(
            "annual_allowance_days IS NULL OR annual_allowance_days >= 0",
            name="allowance_nonneg",
        ),
    )
