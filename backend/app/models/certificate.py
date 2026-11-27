from datetime import date, timedelta

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin

EXPIRING_SOON_DAYS = 30


class Certificate(TimestampMixin, Base):
    """A certificate / qualification document that belongs to one employee."""

    __tablename__ = "certificates"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str | None] = mapped_column(
        String(60)
    )  # training, license, education...
    issuer: Mapped[str | None] = mapped_column(String(200))
    certificate_number: Mapped[str | None] = mapped_column(String(100))
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date | None] = mapped_column(Date)  # NULL = never expires
    notes: Mapped[str | None] = mapped_column(String(500))

    # Stored file (the scan/PDF). Never expose file_path to clients.
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    employee: Mapped["Employee"] = relationship()

    __table_args__ = (
        CheckConstraint(
            "expiry_date IS NULL OR expiry_date >= issue_date",
            name="expiry_after_issue",
        ),
        Index("ix_certificates_employee", "employee_id"),
        Index("ix_certificates_expiry", "expiry_date"),
    )

    @property
    def status(self) -> str:
        """valid | expiring | expired — derived, so it never goes stale in the DB."""
        if self.expiry_date is None:
            return "valid"
        today = date.today()
        if self.expiry_date < today:
            return "expired"
        if self.expiry_date <= today + timedelta(days=EXPIRING_SOON_DAYS):
            return "expiring"
        return "valid"
