"""Shared model helpers. The naming convention lives in app.core.database (re-exported here)."""

import enum
from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import NAMING_CONVENTION  # noqa: F401  (re-export)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


def str_enum(py_enum: type[enum.Enum], name: str) -> SAEnum:
    """VARCHAR + CHECK constraint (easy to migrate, unlike native PostgreSQL enums)."""
    return SAEnum(
        py_enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        validate_strings=True,
        length=30,
        values_callable=lambda e: [m.value for m in e],
    )
