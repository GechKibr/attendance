from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.v1.common import service_errors
from app.core.deps import CurrentDevice, CurrentUser, DbSession, require_permission
from app.models.attendance_correction import AttendanceCorrection
from app.models.attendance_event import AttendanceEvent
from app.models.attendance_record import AttendanceRecord
from app.models.enums import SessionType
from app.models.user import User
from app.schemas.attendance import (
    AttendanceCorrectionCreate,
    AttendanceCorrectionOut,
    AttendanceCorrectionReview,
    AttendanceEventOut,
    AttendanceQuery,
    AttendanceRecordOut,
    DailySessionSummaryOut,
    SessionInfoOut,
    ScanRequest,
    ScanResponse,
)
from app.services import attendance_service, recognition_service

router = APIRouter(tags=["attendance"])


# ------------------------------------------------------------------ kiosk / admin scan
@router.post("/kiosk/scan", response_model=ScanResponse)
@service_errors
def kiosk_scan(payload: ScanRequest, device: CurrentDevice, db: DbSession):
    outcome = recognition_service.process_scan(
        db,
        device,
        payload.frames,
        request_id=payload.request_id,
        requested_action=payload.action,
        occurred_at=payload.occurred_at,
        client_event_id=payload.client_event_id,
        force_session=payload.session_type,
    )
    record_session = None
    if outcome.record is not None:
        record_session = outcome.record.session_type
    return ScanResponse(
        result=outcome.result,
        message=outcome.message,
        employee_id=outcome.employee.id if outcome.employee else None,
        action=outcome.action,
        score=outcome.score,
        scan_log_id=outcome.scan_log_id,
        event_id=outcome.event.id if outcome.event else None,
        record_id=outcome.record.id if outcome.record else None,
        session_type=record_session,
    )


@router.post("/attendance/admin/scan", response_model=ScanResponse)
@service_errors
def admin_scan(
    payload: ScanRequest,
    db: DbSession,
    _: User = Depends(require_permission("attendance", "write")),
):
    """Run a face scan from an authenticated administrator workstation."""
    outcome = recognition_service.process_scan(
        db,
        None,
        payload.frames,
        request_id=payload.request_id,
        requested_action=payload.action,
        occurred_at=payload.occurred_at,
        client_event_id=payload.client_event_id,
        force_session=payload.session_type,
    )
    record_session = None
    if outcome.record is not None:
        record_session = outcome.record.session_type
    return ScanResponse(
        result=outcome.result,
        message=outcome.message,
        employee_id=outcome.employee.id if outcome.employee else None,
        action=outcome.action,
        score=outcome.score,
        scan_log_id=outcome.scan_log_id,
        event_id=outcome.event.id if outcome.event else None,
        record_id=outcome.record.id if outcome.record else None,
        session_type=record_session,
    )


# ------------------------------------------------------------------ session info
@router.get("/attendance/current-session", response_model=SessionInfoOut)
def current_session(
    db: DbSession,
    _: object = Depends(require_permission("attendance", "read")),
):
    """Return which session (morning / afternoon) is currently active or upcoming."""
    return attendance_service.current_session_info(db)


# ------------------------------------------------------------------ daily two-session view
@router.get(
    "/attendance/daily/{employee_id}",
    response_model=DailySessionSummaryOut,
)
def daily_summary(
    employee_id: int,
    work_date: date,
    db: DbSession,
    _: object = Depends(require_permission("attendance", "read")),
):
    """Combined morning + afternoon summary for one employee on a given date."""
    return attendance_service.daily_session_summary(db, employee_id, work_date)


# ------------------------------------------------------------------ records (paginated list)
@router.get("/records", response_model=list[AttendanceRecordOut])
def list_records(
    db: DbSession,
    query: AttendanceQuery = Depends(),
    _: object = Depends(require_permission("attendance", "read")),
):
    stmt = (
        select(AttendanceRecord)
        .options(selectinload(AttendanceRecord.employee))
        .order_by(AttendanceRecord.work_date.desc(), AttendanceRecord.id.desc())
    )
    if query.employee_id is not None:
        stmt = stmt.where(AttendanceRecord.employee_id == query.employee_id)
    if query.start_date is not None:
        stmt = stmt.where(AttendanceRecord.work_date >= query.start_date)
    if query.end_date is not None:
        stmt = stmt.where(AttendanceRecord.work_date <= query.end_date)
    if query.status is not None:
        stmt = stmt.where(AttendanceRecord.status == query.status)
    if query.session_type is not None:
        stmt = stmt.where(AttendanceRecord.session_type == query.session_type)
    return db.scalars(stmt.offset(query.offset).limit(query.size)).all()


@router.get("/records/{record_id}", response_model=AttendanceRecordOut)
def get_record(
    record_id: int,
    db: DbSession,
    _: object = Depends(require_permission("attendance", "read")),
):
    record = db.scalar(
        select(AttendanceRecord)
        .options(selectinload(AttendanceRecord.employee))
        .where(AttendanceRecord.id == record_id)
    )
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attendance record not found.")
    return record


# ------------------------------------------------------------------ events
@router.get("/events", response_model=list[AttendanceEventOut])
def list_events(
    db: DbSession,
    employee_id: int | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 100,
    _: object = Depends(require_permission("attendance", "read")),
):
    stmt = (
        select(AttendanceEvent)
        .order_by(AttendanceEvent.occurred_at.desc())
        .limit(min(limit, 500))
    )
    if employee_id is not None:
        stmt = stmt.where(AttendanceEvent.employee_id == employee_id)
    if start is not None:
        stmt = stmt.where(AttendanceEvent.occurred_at >= start)
    if end is not None:
        stmt = stmt.where(AttendanceEvent.occurred_at < end)
    return db.scalars(stmt).all()


# ------------------------------------------------------------------ corrections
@router.post(
    "/records/{record_id}/corrections",
    response_model=AttendanceCorrectionOut,
    status_code=status.HTTP_201_CREATED,
)
@service_errors
def request_correction(
    record_id: int,
    payload: AttendanceCorrectionCreate,
    user: CurrentUser,
    db: DbSession,
    _: object = Depends(require_permission("correction", "request")),
):
    return attendance_service.request_correction(
        db,
        record_id,
        user.id,
        payload.reason,
        payload.requested_check_in,
        payload.requested_check_out,
    )


@router.get("/corrections", response_model=list[AttendanceCorrectionOut])
def list_corrections(
    db: DbSession,
    status_filter: str | None = None,
    limit: int = 100,
    _: object = Depends(require_permission("correction", "read")),
):
    stmt = (
        select(AttendanceCorrection)
        .order_by(AttendanceCorrection.requested_at.desc())
        .limit(min(limit, 500))
    )
    if status_filter:
        stmt = stmt.where(AttendanceCorrection.status == status_filter)
    return db.scalars(stmt).all()


@router.post(
    "/corrections/{correction_id}/review", response_model=AttendanceCorrectionOut
)
@service_errors
def review_correction(
    correction_id: int,
    payload: AttendanceCorrectionReview,
    user: CurrentUser,
    db: DbSession,
    _: object = Depends(require_permission("correction", "review")),
):
    correction = db.get(AttendanceCorrection, correction_id)
    if correction is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Correction not found.")
    return attendance_service.review_correction(
        db, correction, user.id, payload.approved, payload.decision_note
    )


@router.post("/records/{record_id}/recompute", response_model=AttendanceRecordOut)
@service_errors
def recompute_record(
    record_id: int,
    db: DbSession,
    _: object = Depends(require_permission("attendance", "write")),
):
    record = db.get(AttendanceRecord, record_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attendance record not found.")
    result = attendance_service.recompute_record(db, record)
    db.commit()
    return result
