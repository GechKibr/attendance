from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import EventType, ScanResult
from app.models.mixins import str_enum


class ScanLog(Base):
    """Every recognition attempt, success or not: security audit + threshold tuning."""

    __tablename__ = "scan_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    scanned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    device_id: Mapped[int | None] = mapped_column(
        ForeignKey("devices.id", ondelete="SET NULL")
    )
    matched_employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL")
    )

    # matching metrics
    score: Mapped[float | None] = mapped_column(Float)  # best cosine similarity
    second_best_score: Mapped[float | None] = mapped_column(
        Float
    )  # runner-up (other employee)
    liveness_score: Mapped[float | None] = mapped_column(Float)
    quality_score: Mapped[float | None] = mapped_column(Float)
    threshold_used: Mapped[float | None] = mapped_column(Float)
    processing_ms: Mapped[int | None] = mapped_column(Integer)

    action: Mapped[EventType | None] = mapped_column(str_enum(EventType, "scan_action"))
    result: Mapped[ScanResult] = mapped_column(
        str_enum(ScanResult, "scan_result"), nullable=False
    )
    message: Mapped[str | None] = mapped_column(String(255))
    request_id: Mapped[str | None] = mapped_column(
        String(64), unique=True
    )  # idempotency key

    device: Mapped["Device | None"] = relationship()
    matched_employee: Mapped["Employee | None"] = relationship()

    __table_args__ = (
        Index("ix_scan_logs_scanned_at", "scanned_at"),
        Index("ix_scan_logs_employee_time", "matched_employee_id", "scanned_at"),
        Index("ix_scan_logs_result", "result"),
    )
