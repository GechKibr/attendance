"""whois alembic

Revision ID: 9dba4566fff2
Revises: b90ffed311d7
Create Date: 2026-11-09 03:48:21.908641

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9dba4566fff2'
down_revision: Union[str, Sequence[str], None] = 'b90ffed311d7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
