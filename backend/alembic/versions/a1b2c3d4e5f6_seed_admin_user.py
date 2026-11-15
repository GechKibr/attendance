"""Seed the default administrator account.

Revision ID: a1b2c3d4e5f6
Revises: 354893d86b6f
Create Date: 2026-11-12 10:52:00.000000

"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "354893d86b6f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO users (employee_id, username, password_hash, active, is_superuser)
        SELECT
            1,
            'admin',
            '$argon2id$v=19$m=65536,t=3,p=4$6iny5QsEfSaTu1scIjLQBw$BoDprL3/JO/+lRWZ79vzPYfRC8p06K/FnveUQWE0/eI',
            TRUE,
            TRUE
        WHERE NOT EXISTS (
            SELECT 1
            FROM users
            WHERE username = 'admin' OR employee_id = 1
        )
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM users
        WHERE username = 'admin' AND employee_id = 1
        """
    )
