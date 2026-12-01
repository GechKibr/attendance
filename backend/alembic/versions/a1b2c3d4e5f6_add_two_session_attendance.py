"""Add two-session attendance: session_type column and updated unique constraint

Revision ID: a1b2c3d4e5f6
Revises: fdca18522eed
Create Date: 2026-11-28 17:12:00

Adds:
  - attendance_records.session_type  VARCHAR(30) NULLABLE with CHECK constraint
  - New unique constraint (employee_id, work_date, session_type) replacing the old
    (employee_id, work_date) one — allows two rows per employee per day, one per session.
  - Six new system_settings rows for the two-session schedule.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "beaabdfd96dd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add session_type column (nullable so existing rows stay valid)
    op.add_column(
        "attendance_records",
        sa.Column(
            "session_type",
            sa.String(length=30),
            nullable=True,
        ),
    )

    # 2. Add CHECK constraint for session_type values
    op.create_check_constraint(
        "ck_attendance_records_session_type_valid",
        "attendance_records",
        "session_type IS NULL OR session_type IN ('morning', 'afternoon')",
    )

    # 3. Drop the old (employee_id, work_date) unique constraint
    op.drop_constraint("employee_work_date", "attendance_records", type_="unique")

    # 4. Create new composite unique constraint
    op.create_unique_constraint(
        "employee_work_date_session",
        "attendance_records",
        ["employee_id", "work_date", "session_type"],
    )

    # 5. Seed the six new session-schedule settings (idempotent: ON CONFLICT DO NOTHING)
    op.execute(
        sa.text(
            """
            INSERT INTO system_settings (key, value, description, updated_at)
            VALUES
              ('attendance.morning_start',    '"08:30"',
               'Morning session start time (HH:MM in org timezone, standard clock)',
               now()),
              ('attendance.morning_end',      '"12:00"',
               'Morning session end time (HH:MM in org timezone, standard clock)',
               now()),
              ('attendance.afternoon_start',  '"13:30"',
               'Afternoon session start time (HH:MM in org timezone, standard clock)',
               now()),
              ('attendance.afternoon_end',    '"17:30"',
               'Afternoon session end time (HH:MM in org timezone, standard clock)',
               now()),
              ('attendance.grace_minutes',    '15',
               'Minutes after session start before a check-in counts as late',
               now()),
              ('attendance.lunch_break_minutes', '90',
               'Lunch break duration excluded from total worked minutes',
               now())
            ON CONFLICT (key) DO NOTHING
            """
        )
    )


def downgrade() -> None:
    # Remove the new settings rows
    op.execute(
        sa.text(
            """
            DELETE FROM system_settings
            WHERE key IN (
              'attendance.morning_start',
              'attendance.morning_end',
              'attendance.afternoon_start',
              'attendance.afternoon_end',
              'attendance.grace_minutes',
              'attendance.lunch_break_minutes'
            )
            """
        )
    )

    # Restore old unique constraint (will fail if multiple rows exist for same employee+date)
    op.drop_constraint(
        "employee_work_date_session", "attendance_records", type_="unique"
    )
    op.create_unique_constraint(
        "employee_work_date", "attendance_records", ["employee_id", "work_date"]
    )

    # Remove the check constraint and column
    op.drop_constraint(
        "ck_attendance_records_session_type_valid", "attendance_records", type_="check"
    )
    op.drop_column("attendance_records", "session_type")
