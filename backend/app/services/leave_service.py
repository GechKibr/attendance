"""Leave requests (full day, half day, hourly permission): validation, balance, approval."""

from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.models.attendance_record import AttendanceRecord
from app.models.employee import Employee
from app.models.enums import LeaveStatus, RecordStatus
from app.models.holiday import Holiday
from app.models.leave_request import LeaveRequest
from app.models.leave_type import LeaveType
from app.models.user import User
from app.services import attendance_service, audit_service, notification_service

HOURS_PER_DAY = Decimal(8)
_ACTIVE = (LeaveStatus.PENDING, LeaveStatus.APPROVED)


class LeaveError(Exception):
    """Business-rule violation; map to HTTP 400/409 in the API layer."""


def count_leave_days(db: Session, employee_id: int, start: date, end: date) -> Decimal:
    """Working days in [start, end]: uses the employee's shift calendar (Mon-Fri if none), skips holidays."""
    holidays = set(
        db.scalars(
            select(Holiday.holiday_date).where(Holiday.holiday_date.between(start, end))
        )
    )
    total = Decimal(0)
    day = start
    while day <= end:
        shift = attendance_service.get_shift_for_date(db, employee_id, day)
        working = (
            attendance_service.is_working_day(shift, day)
            if shift
            else day.weekday() < 5
        )
        if working and day not in holidays:
            total += 1
        day += timedelta(days=1)
    return total


def leave_balance(db: Session, employee_id: int, leave_type_id: int, year: int) -> dict:
    leave_type = db.get(LeaveType, leave_type_id)
    if leave_type is None:
        raise LeaveError("Unknown leave type.")
    rows = db.scalars(
        select(LeaveRequest).where(
            LeaveRequest.employee_id == employee_id,
            LeaveRequest.leave_type_id == leave_type_id,
            LeaveRequest.status.in_(_ACTIVE),
            LeaveRequest.start_date.between(date(year, 1, 1), date(year, 12, 31)),
        )
    )
    used = pending = Decimal(0)
    for r in rows:
        if r.status == LeaveStatus.APPROVED:
            used += r.days
        else:
            pending += r.days
    allowance = leave_type.annual_allowance_days
    return {
        "allowance": allowance,
        "used": used,
        "pending": pending,
        "remaining": None if allowance is None else allowance - used - pending,
    }


def _overlapping(
    db: Session,
    employee_id: int,
    start: date,
    end: date,
    statuses,
    exclude_id: int | None = None,
):
    stmt = select(LeaveRequest).where(
        LeaveRequest.employee_id == employee_id,
        LeaveRequest.status.in_(statuses),
        LeaveRequest.start_time.is_(None),
        LeaveRequest.start_date <= end,
        LeaveRequest.end_date >= start,
    )
    if exclude_id is not None:
        stmt = stmt.where(LeaveRequest.id != exclude_id)
    return db.scalars(stmt).first()


def create_request(
    db: Session,
    employee_id: int,
    leave_type_id: int,
    start_date: date,
    end_date: date,
    requested_by: int | None,
    reason: str | None = None,
    half_day: bool = False,
    start_time: time | None = None,
    end_time: time | None = None,
) -> LeaveRequest:
    employee = db.get(Employee, employee_id)
    leave_type = db.get(LeaveType, leave_type_id)
    if employee is None or not employee.active:
        raise LeaveError("Employee not found or inactive.")
    if leave_type is None or not leave_type.active:
        raise LeaveError("Unknown or inactive leave type.")
    if end_date < start_date:
        raise LeaveError("End date is before start date.")

    if leave_type.is_hourly:
        if start_time is None or end_time is None:
            raise LeaveError("Start and end time are required for this leave type.")
        if start_date != end_date:
            raise LeaveError("An hourly permission must be within one day.")
        if end_time <= start_time:
            raise LeaveError("End time must be after start time.")
        hours = Decimal(
            (
                datetime.combine(start_date, end_time)
                - datetime.combine(start_date, start_time)
            ).total_seconds()
        ) / Decimal(3600)
        days = max(
            Decimal("0.1"),
            (hours / HOURS_PER_DAY).quantize(Decimal("0.1"), ROUND_HALF_UP),
        )
    else:
        if start_time is not None or end_time is not None:
            raise LeaveError("This leave type does not use start/end times.")
        if half_day:
            if start_date != end_date:
                raise LeaveError("A half day must be a single date.")
            days = Decimal("0.5")
        else:
            days = count_leave_days(db, employee_id, start_date, end_date)
        if days <= 0:
            raise LeaveError("The selected dates contain no working days.")
        if _overlapping(db, employee_id, start_date, end_date, _ACTIVE):
            raise LeaveError("These dates overlap an existing leave request.")

    if leave_type.annual_allowance_days is not None:
        bal = leave_balance(db, employee_id, leave_type_id, start_date.year)
        if days > bal["remaining"]:
            raise LeaveError(
                f"Not enough balance: {bal['remaining']} day(s) remaining."
            )

    req = LeaveRequest(
        employee_id=employee_id,
        leave_type_id=leave_type_id,
        start_date=start_date,
        end_date=end_date,
        start_time=start_time,
        end_time=end_time,
        days=days,
        reason=reason,
        requested_by=requested_by,
    )
    db.add(req)
    db.flush()

    if not leave_type.requires_approval:
        req.status, req.reviewed_at = LeaveStatus.APPROVED, utcnow()
        _apply_to_records(db, req)
    else:
        notification_service.notify_permission_holders(
            db,
            "leave",
            "review",
            "leave.pending",
            f"Leave request: {employee.full_name}",
            body=f"{leave_type.name}, {start_date} to {end_date} ({days} day(s))",
            data={"leave_request_id": req.id},
            exclude_user_id=requested_by,
        )
    audit_service.log(
        db,
        requested_by,
        "leave.request",
        "leave_request",
        req.id,
        {"employee_id": employee_id, "type": leave_type.code, "days": str(days)},
    )
    db.commit()
    return req


def review_request(
    db: Session,
    req: LeaveRequest,
    reviewer_id: int,
    approve: bool,
    note: str | None = None,
) -> LeaveRequest:
    if req.status != LeaveStatus.PENDING:
        raise LeaveError("This request was already reviewed.")
    if req.requested_by == reviewer_id:
        raise LeaveError("You cannot review your own request.")
    if (
        approve
        and req.start_time is None
        and _overlapping(
            db,
            req.employee_id,
            req.start_date,
            req.end_date,
            (LeaveStatus.APPROVED,),
            exclude_id=req.id,
        )
    ):
        raise LeaveError("Overlaps an already approved leave.")

    req.status = LeaveStatus.APPROVED if approve else LeaveStatus.REJECTED
    req.reviewed_by, req.reviewed_at, req.decision_note = reviewer_id, utcnow(), note
    if approve:
        _apply_to_records(db, req)

    for user in db.scalars(select(User).where(User.employee_id == req.employee_id)):
        notification_service.notify_user(
            db,
            user.id,
            "leave.reviewed",
            f"Your leave request was {'approved' if approve else 'rejected'}",
            body=note,
            data={"leave_request_id": req.id},
        )
    audit_service.log(
        db,
        reviewer_id,
        "leave.approve" if approve else "leave.reject",
        "leave_request",
        req.id,
    )
    db.commit()
    return req


def cancel_request(db: Session, req: LeaveRequest, user_id: int | None) -> LeaveRequest:
    """Pending requests can always be cancelled; approved ones only before they start."""
    if req.status == LeaveStatus.APPROVED:
        if req.start_date <= attendance_service.to_local(utcnow()).date():
            raise LeaveError("An approved leave that has started cannot be cancelled.")
        for rec in db.scalars(
            select(AttendanceRecord).where(AttendanceRecord.leave_request_id == req.id)
        ):
            if rec.check_in is None:
                db.delete(
                    rec
                )  # the nightly job re-creates the day with the correct status
    elif req.status != LeaveStatus.PENDING:
        raise LeaveError("Only pending or future approved requests can be cancelled.")
    req.status = LeaveStatus.CANCELLED
    audit_service.log(db, user_id, "leave.cancel", "leave_request", req.id)
    db.commit()
    return req


def _apply_to_records(db: Session, req: LeaveRequest) -> None:
    """Days already marked absent become on_leave (the nightly job handles future days)."""
    if req.start_time is not None:
        return
    for rec in db.scalars(
        select(AttendanceRecord).where(
            AttendanceRecord.employee_id == req.employee_id,
            AttendanceRecord.work_date.between(req.start_date, req.end_date),
            AttendanceRecord.check_in.is_(None),
            AttendanceRecord.status == RecordStatus.ABSENT,
        )
    ):
        rec.status, rec.leave_request_id = RecordStatus.ON_LEAVE, req.id
