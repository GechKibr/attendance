from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models.attendance import (
    AttendanceDayResponse,
    AttendanceResponse,
)
from app.schema.schema import (
    AttendanceRecord,
    Employee as EmployeeRecord,
)


from .common import attendance_status, recognize_scan, server_now

router = APIRouter(tags=["attendance"])


@router.post("/api/attendance/check-in")
async def check_in(
    photo: UploadFile = File(...), db: Session = Depends(get_db)
) -> dict[str, object]:
    employee_id, score, scan = await recognize_scan("check_in", photo, db)
    today = server_now().date()
    record = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.work_date == today,
        )
        .first()
    )
    if record is not None and record.check_in is not None:
        scan.result = "refused"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Already checked in today.",
        )

    now = server_now()
    if record is None:
        record = AttendanceRecord(employee_id=employee_id, work_date=today)
        db.add(record)
    record.check_in = now
    record.status = attendance_status(now)
    record.match_score = score
    db.commit()
    return {
        "message": "Check-in recorded successfully",
        "employee_id": employee_id,
        "time": now,
        "status": record.status,
    }


@router.post("/api/attendance/check-out")
async def check_out(
    photo: UploadFile = File(...), db: Session = Depends(get_db)
) -> dict[str, object]:
    employee_id, score, scan = await recognize_scan("check_out", photo, db)
    record = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.work_date == server_now().date(),
        )
        .first()
    )
    if record is None or record.check_in is None:
        scan.result = "refused"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot check out without a prior check-in.",
        )

    now = server_now()
    if now - record.check_in < timedelta(
        seconds=settings.minimum_checkout_gap_seconds
    ):
        scan.result = "refused"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Check-out is not allowed within "
                f"{settings.minimum_checkout_gap_seconds} seconds of check-in."
            ),
        )
    record.check_out = now
    record.match_score = score
    db.commit()
    return {
        "message": "Check-out recorded successfully",
        "employee_id": employee_id,
        "time": now,
    }


@router.get("/api/attendance", response_model=AttendanceDayResponse)
def get_daily_attendance(
    day: date, db: Session = Depends(get_db)
) -> AttendanceDayResponse:
    records = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.work_date == day)
        .order_by(AttendanceRecord.employee_id)
        .all()
    )
    present_ids = {record.employee_id for record in records}
    active_ids = {
        employee.id
        for employee in db.query(EmployeeRecord)
        .filter(EmployeeRecord.active.is_(True))
        .all()
    }
    return AttendanceDayResponse(
        day=day,
        records=[AttendanceResponse.model_validate(record) for record in records],
        absent_employee_ids=sorted(active_ids - present_ids),
    )
