"""Seed the initial system settings.

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-11-14 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.models.seed_data import DEFAULT_SETTINGS

revision: str = "b2c3d4e5f6a7"
down_revision: str | Sequence[str] | None = "a1b2c3d4e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    settings = sa.table(
        "system_settings",
        sa.column("key", sa.String(length=100)),
        sa.column("value", postgresql.JSONB()),
        sa.column("description", sa.String(length=255)),
    )
    statement = postgresql.insert(settings).values(
        [
            {"key": key, "value": value, "description": description}
            for key, (value, description) in DEFAULT_SETTINGS.items()
        ]
    )
    op.execute(statement.on_conflict_do_nothing(index_elements=["key"]))


def downgrade() -> None:
    keys = ", ".join(
        f"'{key.replace(chr(39), chr(39) * 2)}'" for key in DEFAULT_SETTINGS
    )
    op.execute(
        sa.text(
            "DELETE FROM system_settings "
            "WHERE updated_by IS NULL AND key IN (" + keys + ")"
        )
    )
