from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import ConsentType
from app.models.mixins import str_enum


class Consent(Base):
    """Legal record that the employee agreed to biometric processing."""

    __tablename__ = "consents"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False
    )
    consent_type: Mapped[ConsentType] = mapped_column(
        str_enum(ConsentType, "consent_type"), nullable=False
    )
    policy_version: Mapped[str] = mapped_column(String(20), nullable=False)
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    document_ref: Mapped[str | None] = mapped_column(
        String(500)
    )  # path/URL of signed form
    recorded_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    employee: Mapped["Employee"] = relationship(back_populates="consents")

    __table_args__ = (
        CheckConstraint(
            "withdrawn_at IS NULL OR withdrawn_at >= granted_at",
            name="withdrawn_after_grant",
        ),
        Index("ix_consents_employee_type", "employee_id", "consent_type"),
    )

    @property
    def is_active(self) -> bool:
        return self.withdrawn_at is None
