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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import EnrollmentStatus
from app.models.mixins import str_enum


class EnrollmentSession(Base):
    """Guided capture flow: capture N poses -> admin review -> templates become active."""

    __tablename__ = "enrollment_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[EnrollmentStatus] = mapped_column(
        str_enum(EnrollmentStatus, "enrollment_status"),
        default=EnrollmentStatus.IN_PROGRESS,
        nullable=False,
    )
    captured_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    started_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    employee: Mapped["Employee"] = relationship(back_populates="enrollment_sessions")
    templates: Mapped[list["FaceTemplate"]] = relationship(
        back_populates="enrollment_session"
    )

    __table_args__ = (
        CheckConstraint("captured_count >= 0", name="count_nonneg"),
        Index("ix_enrollment_sessions_status", "status"),
    )
