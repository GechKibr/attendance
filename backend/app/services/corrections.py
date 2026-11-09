from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Query, Session

from app.schemas.attendance import AttendanceCorrection, AttendanceRecord
from app.schemas.employee import Employee
from app.services.attendance_rules import attendance_status, status_after_checkout


def corrections_visible_to_manager(
    query: Query,
    manager_id: int,
    db: Session,
) -> Query:
    manager_department = (
        db.query(Employee.department_id)
        .filter(Employee.id == manager_id)
        .scalar()
    )
    if manager_department is None:
        return query.filter(False)

    return (
        query.join(
            AttendanceRecord,
            AttendanceRecord.id == AttendanceCorrection.record_id,
        )
        .join(Employee, Employee.id == AttendanceRecord.employee_id)
        .filter(Employee.department_id == manager_department)
    )


def apply_correction_decision(
    correction: AttendanceCorrection,
    decision: str,
    decision_note: str | None,
    reviewer_id: int,
    db: Session,
) -> AttendanceCorrection:
    correction.status = decision
    correction.reviewed_by = reviewer_id
    correction.reviewed_at = datetime.utcnow()
    correction.decision_note = decision_note

    if decision == "approved":
        correction.record.check_in = correction.requested_check_in
        correction.record.check_out = correction.requested_check_out
        if correction.record.check_in is None:
            correction.record.status = "absent"
        else:
            correction.record.status = attendance_status(
                correction.record.check_in,
                correction.record.employee_id,
                db,
            )
            if correction.record.check_out is not None:
                correction.record.status = status_after_checkout(
                    correction.record.status,
                    correction.record.check_out,
                    correction.record.employee_id,
                    db,
                )

    return correction
