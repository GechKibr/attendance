"""add Phase 1 data integrity constraints

Revision ID: 8d8e6e2b1f2c
Revises: 5696cbca774d
Create Date: 2026-11-06 02:40:00
"""

from typing import Sequence, Union

from alembic import op


revision: str = "8d8e6e2b1f2c"
down_revision: Union[str, Sequence[str], None] = "5696cbca774d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_face_template_employee",
        "face_templates",
        ["employee_id"],
    )
    op.create_check_constraint(
        "ck_attendance_status",
        "attendance_records",
        "status IN ('on_time', 'late')",
    )
    op.create_check_constraint(
        "ck_scan_log_action",
        "scan_logs",
        "action IN ('check_in', 'check_out')",
    )
    op.create_check_constraint(
        "ck_scan_log_result",
        "scan_logs",
        "result IN ('matched', 'unmatched', 'no_face', 'refused')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_scan_log_result", "scan_logs", type_="check")
    op.drop_constraint("ck_scan_log_action", "scan_logs", type_="check")
    op.drop_constraint(
        "ck_attendance_status",
        "attendance_records",
        type_="check",
    )
    op.drop_constraint(
        "uq_face_template_employee",
        "face_templates",
        type_="unique",
    )
