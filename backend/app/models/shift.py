from datetime import time

from sqlalchemy import Boolean, CheckConstraint, Integer, SmallInteger, String, Time
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin


class Shift(TimestampMixin, Base):
    __tablename__ = "shifts"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    grace_minutes: Mapped[int] = mapped_column(
        Integer, default=15, server_default="15", nullable=False
    )
    # minimum worked minutes to count as a full day (below this -> half_day)
    min_full_day_minutes: Mapped[int | None] = mapped_column(Integer)
    break_minutes: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )

    # Monday=0 ... Sunday=6
    working_days: Mapped[list[int]] = mapped_column(
        ARRAY(SmallInteger),
        default=lambda: [0, 1, 2, 3, 4],
        server_default="{0,1,2,3,4}",
        nullable=False,
    )
    active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )

    assignments: Mapped[list["EmployeeShift"]] = relationship(back_populates="shift")

    __table_args__ = (
        CheckConstraint("grace_minutes >= 0", name="grace_nonneg"),
        CheckConstraint("break_minutes >= 0", name="break_nonneg"),
        CheckConstraint(
            "cardinality(working_days) > 0 AND working_days <@ ARRAY[0,1,2,3,4,5,6]::smallint[]",
            name="working_days_valid",
        ),
    )

    @property
    def crosses_midnight(self) -> bool:
        """Night shift e.g. 22:00 -> 06:00. work_date = the day the shift STARTS."""
        return self.end_time <= self.start_time
