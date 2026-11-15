from datetime import datetime

import numpy as np
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    LargeBinary,
    SmallInteger,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class FaceTemplate(Base):
    """
    One row = one enrolled embedding (several per employee: angle / light / glasses).
    Store float32, L2-NORMALIZED vectors so cosine similarity == dot product.
    Embeddings from different models are NOT comparable -> model name/version stored.
    """

    __tablename__ = "face_templates"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    enrollment_session_id: Mapped[int | None] = mapped_column(
        ForeignKey("enrollment_sessions.id", ondelete="SET NULL"), index=True
    )

    embedding: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    embedding_dim: Mapped[int] = mapped_column(SmallInteger, nullable=False)  # e.g. 512
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    model_version: Mapped[str] = mapped_column(String(50), nullable=False)

    quality_score: Mapped[float | None] = mapped_column(Float)
    pose_label: Mapped[str | None] = mapped_column(
        String(20)
    )  # front / left / right / up / down

    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    enrolled_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    employee: Mapped["Employee"] = relationship(back_populates="face_templates")
    enrollment_session: Mapped["EnrollmentSession | None"] = relationship(
        back_populates="templates"
    )

    __table_args__ = (
        CheckConstraint("embedding_dim > 0", name="dim_positive"),
        CheckConstraint(
            "octet_length(embedding) = embedding_dim * 4", name="size_matches_dim"
        ),
        Index(
            "ix_face_templates_active_model", "is_active", "model_name", "model_version"
        ),
    )

    @classmethod
    def from_vector(
        cls,
        employee_id: int,
        vec: np.ndarray,
        model_name: str,
        model_version: str,
        **kw,
    ) -> "FaceTemplate":
        v = np.asarray(vec, dtype=np.float32).ravel()
        v = v / (np.linalg.norm(v) + 1e-12)
        return cls(
            employee_id=employee_id,
            embedding=v.tobytes(),
            embedding_dim=int(v.size),
            model_name=model_name,
            model_version=model_version,
            **kw,
        )

    def to_vector(self) -> np.ndarray:
        return np.frombuffer(self.embedding, dtype=np.float32)
