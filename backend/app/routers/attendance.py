from __future__ import annotations

from datetime import date, datetime, timedelta

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import require_permission

from app.models.attendance import (
    AttendanceDayResponse,
    AttendanceResponse,
)

from app.schemas import (
    User,
    AttendanceRecord,
    Employee as EmployeeRecord,
    )

from app.services.attendance_rules import (
    attendance_status as shift_attendance_status,
    is_working_day,
    status_after_checkout,
)

from .common import recognize_scan, server_now


router = APIRouter(prefix='/attendance', tags=["Attendance"])


# ---------------------------------------------------------
# Authorization helpers
# ---------------------------------------------------------

def require_employee_link(user: User) -> int:
    """Require an authenticated account linked to an employee."""

    if user.employee_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is not linked to an employee.",
        )

    return user.employee_id


# def require_attendance_admin(user: User) -> None:
#     """Allow only administrative attendance roles."""

#     if not (
#         user.has_role("admin")
#         or user.has_role("hr_admin")
#     ):
#         raise HTTPException(
#             status_code=status.HTTP_403_FORBIDDEN,
#             detail="You do not have permission to access this resource.",
#         )


def verify_scan_owner(
    user: User,
    recognized_employee_id: int,
    scan,
    db: Session,
) -> None:
    """Ensure the recognized face belongs to the logged-in employee."""

    employee_id = require_employee_link(user)

    if recognized_employee_id != employee_id:
        scan.result = "refused"
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The scanned face does not match your employee profile.",
        )


# ---------------------------------------------------------
# My attendance
# ---------------------------------------------------------

@router.get(
    "/me",
    response_model=list[AttendanceResponse],
)
def get_my_attendance(
    month: str,
    user: User = Depends(require_permission("attendance", "read")),
    db: Session = Depends(get_db),
):
    employee_id = require_employee_link(user)

    try:
        if len(month) != 7:
            raise ValueError("Invalid month format")

        first_day = datetime.strptime(
            month,
            "%Y-%m",
        ).date().replace(day=1)

    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="month must use YYYY-MM format.",
        )

    if first_day.month == 12:
        next_month = date(
            first_day.year + 1,
            1,
            1,
        )
    else:
        next_month = date(
            first_day.year,
            first_day.month + 1,
            1,
        )

    return (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.work_date >= first_day,
            AttendanceRecord.work_date < next_month,
        )
        .order_by(AttendanceRecord.work_date.asc())
        .all()
    )


# ---------------------------------------------------------
# Check-in
# ---------------------------------------------------------

@router.post("/check-in")
async def check_in(
    photo: UploadFile = File(...),
    user: User = Depends(require_permission("attendance", "create")),
    db: Session = Depends(get_db),
):
    # An account without an employee link must not scan.
    employee_id = require_employee_link(user)

    now = server_now()
    work_date = now.date()

    recognized_id, score, scan = await recognize_scan(
        "check_in",
        photo,
        db,
    )

    verify_scan_owner(
        user,
        recognized_id,
        scan,
        db,
    )

    record = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.work_date == work_date,
        )
        .with_for_update()
        .first()
    )

    if record is not None and record.check_in is not None:
        scan.result = "refused"
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Already checked in for this work date.",
        )

    if record is None:
        record = AttendanceRecord(
            employee_id=employee_id,
            work_date=work_date,
        )
        db.add(record)

    record.check_in = now

    record.status = shift_attendance_status(
        now,
        employee_id,
        db,
    )

    record.match_score = score

    try:
        db.commit()
        db.refresh(record)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An attendance record already exists for this employee and date.",
        )

    return {
        "message": "Check-in recorded successfully.",
        "employee_id": employee_id,
        "time": now,
        "status": record.status,
    }


# ---------------------------------------------------------
# Check-out
# ---------------------------------------------------------

@router.post("/check-out")
async def check_out(
    photo: UploadFile = File(...),
    user: User = Depends(require_permission("attendance", "create")),
    db: Session = Depends(get_db),
):
    employee_id = require_employee_link(user)

    now = server_now()

    recognized_id, score, scan = await recognize_scan(
        "check_out",
        photo,
        db,
    )

    verify_scan_owner(
        user,
        recognized_id,
        scan,
        db,
    )

    # Search today and yesterday to support overnight shifts.
    earliest_work_date = now.date() - timedelta(days=1)

    record = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.work_date >= earliest_work_date,
            AttendanceRecord.work_date <= now.date(),
            AttendanceRecord.check_in.is_not(None),
            AttendanceRecord.check_out.is_(None),
        )
        .order_by(AttendanceRecord.work_date.desc())
        .with_for_update()
        .first()
    )

    if record is None:
        scan.result = "refused"
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No open check-in record was found.",
        )

    if now - record.check_in < timedelta(
        seconds=settings.minimum_checkout_gap_seconds
    ):
        scan.result = "refused"
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Check-out is not allowed within "
                f"{settings.minimum_checkout_gap_seconds} seconds "
                "of check-in."
            ),
        )

    record.check_out = now

    record.status = status_after_checkout(
        record.status,
        now,
        employee_id,
        db,
    )

    record.match_score = score

    try:
        db.commit()
        db.refresh(record)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The attendance record could not be updated.",
        )

    return {
        "message": "Check-out recorded successfully.",
        "employee_id": employee_id,
        "work_date": record.work_date,
        "time": now,
        "status": record.status,
    }


# ---------------------------------------------------------
# Daily attendance
# ---------------------------------------------------------

@router.get(
    "/attendance",
    response_model=AttendanceDayResponse,
)
def get_daily_attendance(
    day: date,
    user: User = Depends(require_permission("attendance", "read")),
    db: Session = Depends(get_db),
) -> AttendanceDayResponse:

    is_admin = (
        user.has_role("admin")
        or user.has_role("hr_admin")
    )

    is_employee = user.has_role("employee")

    if not is_admin and not is_employee:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view attendance.",
        )

    query = db.query(AttendanceRecord).filter(
        AttendanceRecord.work_date == day
    )

    if is_employee and not is_admin:
        employee_id = require_employee_link(user)

        query = query.filter(
            AttendanceRecord.employee_id == employee_id
        )

    records = (
        query
        .order_by(AttendanceRecord.employee_id.asc())
        .all()
    )

    active_query = db.query(EmployeeRecord).filter(
        EmployeeRecord.active.is_(True)
    )

    if is_employee and not is_admin:
        active_query = active_query.filter(
            EmployeeRecord.id == user.employee_id
        )

    active_employees = active_query.all()

    active_ids = {
        employee.id
        for employee in active_employees
    }

    present_ids = {
        record.employee_id
        for record in records
        if record.check_in is not None
    }

    absent_ids = sorted(
        employee_id
        for employee_id in active_ids - present_ids
        if is_working_day(employee_id, day, db)
    )

    return AttendanceDayResponse(
        day=day,
        records=[
            AttendanceResponse.model_validate(record)
            for record in records
        ],
        absent_employee_ids=absent_ids,
    )
