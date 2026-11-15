"""Attendance rules: which shift/work-day a punch belongs to, check-in vs check-out, daily
summaries (late/early/worked/overtime/status), corrections and the nightly job.

Model: attendance_events are immutable raw punches. attendance_records is a derived summary,
recomputed from the record's events by recompute_record(). Corrections add CORRECTION events,
which override the raw ones, so the original punches are never lost.

Work day = the day the shift STARTS (night shift 22:00-06:00 scanned out at 06:05 belongs to
the previous calendar day). All stored times are UTC; shift times are interpreted in the
organization time zone (settings.timezone).
"""

from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import as_utc, utcnow
from app.core.config import settings
from app.models.attendance_correction import AttendanceCorrection
from app.models.attendance_event import AttendanceEvent
from app.models.attendance_record import AttendanceRecord
from app.models.employee import Employee
from app.models.employee_shift import EmployeeShift
from app.models.enums import (
    CorrectionStatus,
    EventSource,
    EventType,
    LeaveStatus,
    RecordStatus,
)
from app.models.holiday import Holiday
from app.models.leave_request import LeaveRequest
from app.models.shift import Shift
from app.services import audit_service, notification_service, settings_service

# A punch up to EARLY_MARGIN before the shift starts / LATE_MARGIN after it ends still belongs to it.
EARLY_MARGIN = timedelta(hours=3)
LATE_MARGIN = timedelta(hours=4)


class AttendanceError(Exception):
    """Business-rule violation; map to HTTP 400/409 in the API layer."""


# ------------------------------------------------------------------ time and shift helpers
def to_local(dt: datetime) -> datetime:
    return as_utc(dt).astimezone(settings.tzinfo)


def get_shift_for_date(db: Session, employee_id: int, day: date) -> Shift | None:
    stmt = (
        select(Shift)
        .join(EmployeeShift, EmployeeShift.shift_id == Shift.id)
        .where(
            EmployeeShift.employee_id == employee_id,
            EmployeeShift.from_date <= day,
            or_(EmployeeShift.to_date.is_(None), EmployeeShift.to_date >= day),
        )
        .order_by(EmployeeShift.from_date.desc())
        .limit(1)
    )
    return db.scalars(stmt).first()


def shift_window(shift: Shift, work_date: date) -> tuple[datetime, datetime]:
    """(start, end) of the shift for a work day, timezone-aware (end is next day for night shifts)."""
    tz = settings.tzinfo
    start = datetime.combine(work_date, shift.start_time, tzinfo=tz)
    end_day = work_date + timedelta(days=1) if shift.crosses_midnight else work_date
    return start, datetime.combine(end_day, shift.end_time, tzinfo=tz)


def is_working_day(shift: Shift, day: date) -> bool:
    return day.weekday() in (shift.working_days or [])


def resolve_work_date(
    db: Session, employee_id: int, occurred_at: datetime
) -> tuple[date, Shift | None]:
    """Find the work day (and shift) a punch belongs to; handles night shifts."""
    local = to_local(occurred_at)
    today = local.date()
    matches = []
    for work_date in (today, today - timedelta(days=1)):
        shift = get_shift_for_date(db, employee_id, work_date)
        if shift is None or not is_working_day(shift, work_date):
            continue
        start, end = shift_window(shift, work_date)
        if start - EARLY_MARGIN <= local <= end + LATE_MARGIN:
            matches.append((start, work_date, shift))
    if matches:
        _, work_date, shift = max(
            matches, key=lambda m: m[0]
        )  # most recent shift start wins
        return work_date, shift
    return today, None  # outside any shift window (off day / extra work)


def _get_record(
    db: Session, employee_id: int, work_date: date
) -> AttendanceRecord | None:
    return db.scalars(
        select(AttendanceRecord).where(
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.work_date == work_date,
        )
    ).first()


def _get_or_create_record(
    db: Session, employee_id: int, work_date: date, shift: Shift | None
) -> AttendanceRecord:
    record = _get_record(db, employee_id, work_date)
    if record is not None:
        if record.shift_id is None and shift is not None:
            record.shift_id = shift.id
        return record
    try:
        with (
            db.begin_nested()
        ):  # two simultaneous first scans: the loser re-reads the winner's row
            record = AttendanceRecord(
                employee_id=employee_id,
                work_date=work_date,
                shift_id=shift.id if shift else None,
            )
            db.add(record)
            db.flush()
    except IntegrityError:
        record = _get_record(db, employee_id, work_date)
    return record


def next_event_type(
    db: Session, employee_id: int, occurred_at: datetime
) -> tuple[EventType, date, Shift | None, AttendanceRecord | None]:
    """First scan of the work day = check-in; any later scan = check-out."""
    work_date, shift = resolve_work_date(db, employee_id, occurred_at)
    record = _get_record(db, employee_id, work_date)
    etype = (
        EventType.CHECK_IN
        if record is None or record.check_in is None
        else EventType.CHECK_OUT
    )
    return etype, work_date, shift, record


# ------------------------------------------------------------------ punches
def record_punch(
    db: Session,
    employee_id: int,
    occurred_at: datetime,
    *,
    event_type: EventType | None = None,
    source: EventSource = EventSource.FACE,
    device_id: int | None = None,
    scan_log_id: int | None = None,
    match_score: float | None = None,
    created_by: int | None = None,
    client_event_id: str | None = None,
) -> tuple[AttendanceEvent, AttendanceRecord, bool]:
    """Store a punch and update the daily record. Returns (event, record, created).

    Idempotent for offline kiosks: the same (device_id, client_event_id) is stored once.
    Does not commit; the caller commits.
    """
    if device_id is not None and client_event_id:
        existing = db.scalars(
            select(AttendanceEvent).where(
                AttendanceEvent.device_id == device_id,
                AttendanceEvent.client_event_id == client_event_id,
            )
        ).first()
        if existing is not None:
            return existing, db.get(AttendanceRecord, existing.record_id), False

    occurred_at = as_utc(occurred_at)
    auto_type, work_date, shift, _ = next_event_type(db, employee_id, occurred_at)
    record = _get_or_create_record(db, employee_id, work_date, shift)
    event = AttendanceEvent(
        employee_id=employee_id,
        event_type=event_type or auto_type,
        occurred_at=occurred_at,
        source=source,
        device_id=device_id,
        scan_log_id=scan_log_id,
        match_score=match_score,
        created_by=created_by,
        client_event_id=client_event_id,
        record_id=record.id,
    )
    db.add(event)
    db.flush()
    recompute_record(db, record, shift)
    return event, record, True


def record_manual_punch(
    db: Session,
    employee_id: int,
    event_type: EventType,
    occurred_at: datetime,
    created_by: int,
    ip: str | None = None,
) -> AttendanceEvent:
    """HR enters a punch by hand (camera failure, visitor day...). Audited."""
    if as_utc(occurred_at) > utcnow() + timedelta(minutes=5):
        raise AttendanceError("A punch cannot be in the future.")
    event, record, _ = record_punch(
        db,
        employee_id,
        occurred_at,
        event_type=event_type,
        source=EventSource.MANUAL,
        created_by=created_by,
    )
    audit_service.log(
        db,
        created_by,
        "attendance.manual_punch",
        "attendance_record",
        record.id,
        {
            "employee_id": employee_id,
            "type": event_type.value,
            "at": as_utc(occurred_at).isoformat(),
        },
        ip,
    )
    db.commit()
    return event


# ------------------------------------------------------------------ summary
def recompute_record(
    db: Session, record: AttendanceRecord, shift: Shift | None = None
) -> AttendanceRecord:
    """Rebuild check_in/out, minutes and status from the record's events."""
    events = list(
        db.scalars(
            select(AttendanceEvent)
            .where(AttendanceEvent.record_id == record.id)
            .order_by(AttendanceEvent.occurred_at, AttendanceEvent.id)
        )
    )
    if not events:
        return record
    if shift is None and record.shift_id is not None:
        shift = db.get(Shift, record.shift_id)

    def pick(kind: EventType, earliest: bool):
        corr = [
            e
            for e in events
            if e.event_type == kind and e.source == EventSource.CORRECTION
        ]
        if corr:
            return max(corr, key=lambda e: e.id)  # newest approved correction wins
        raw = [
            e
            for e in events
            if e.event_type == kind and e.source != EventSource.CORRECTION
        ]
        if not raw:
            return None
        key = lambda e: as_utc(e.occurred_at)
        return min(raw, key=key) if earliest else max(raw, key=key)

    ev_in, ev_out = (
        pick(EventType.CHECK_IN, earliest=True),
        pick(EventType.CHECK_OUT, earliest=False),
    )
    if ev_in and ev_out and as_utc(ev_out.occurred_at) <= as_utc(ev_in.occurred_at):
        ev_out = None  # a check-out must come after the check-in

    record.check_in = ev_in.occurred_at if ev_in else None
    record.check_out = ev_out.occurred_at if ev_out else None
    record.check_in_score = ev_in.match_score if ev_in else None
    record.check_out_score = ev_out.match_score if ev_out else None
    _apply_metrics(db, record, shift)
    db.flush()
    return record


def _minutes(delta: timedelta) -> int:
    return max(0, int(delta.total_seconds() // 60))


def _apply_metrics(db: Session, record: AttendanceRecord, shift: Shift | None) -> None:
    record.late_minutes = record.early_leave_minutes = record.overtime_minutes = 0
    record.worked_minutes = None
    if record.check_in is None:
        record.status = RecordStatus.INCOMPLETE  # a check-out without any check-in
        return

    cin = to_local(record.check_in)
    start = end = None
    if shift is not None:
        start, end = shift_window(shift, record.work_date)
        if cin > start + timedelta(minutes=shift.grace_minutes):
            record.late_minutes = _minutes(cin - start)

    if record.check_out is None:
        record.status = (
            RecordStatus.LATE if record.late_minutes else RecordStatus.ON_TIME
        )
        return

    cout = to_local(record.check_out)
    worked = _minutes(cout - cin)
    if shift is not None:
        worked = max(0, worked - shift.break_minutes)
        record.early_leave_minutes = _minutes(end - cout)
        record.overtime_minutes = _minutes(cout - end)
    record.worked_minutes = worked

    default_threshold = int(settings_service.get(db, "attendance.half_day_minutes"))
    threshold = (
        shift.min_full_day_minutes
        if shift and shift.min_full_day_minutes
        else default_threshold
    )
    if worked < threshold:
        record.status = RecordStatus.HALF_DAY
    else:
        record.status = (
            RecordStatus.LATE if record.late_minutes else RecordStatus.ON_TIME
        )


# ------------------------------------------------------------------ corrections
def request_correction(
    db: Session,
    record_id: int,
    requested_by: int,
    reason: str,
    requested_check_in: datetime | None = None,
    requested_check_out: datetime | None = None,
) -> AttendanceCorrection:
    record = db.get(AttendanceRecord, record_id)
    if record is None:
        raise AttendanceError("Attendance record not found.")
    if not reason or not reason.strip():
        raise AttendanceError("A reason is required.")
    if requested_check_in is None and requested_check_out is None:
        raise AttendanceError("Request a new check-in time, check-out time, or both.")
    for value in (requested_check_in, requested_check_out):
        if value is not None:
            if value.tzinfo is None:
                raise AttendanceError("Times must include a time zone.")
            if as_utc(value) > utcnow() + timedelta(minutes=5):
                raise AttendanceError("A corrected time cannot be in the future.")

    new_in = requested_check_in or record.check_in
    new_out = requested_check_out or record.check_out
    if new_in and new_out and as_utc(new_out) <= as_utc(new_in):
        raise AttendanceError("Check-out must be after check-in.")

    pending = db.scalars(
        select(AttendanceCorrection).where(
            AttendanceCorrection.record_id == record_id,
            AttendanceCorrection.status == CorrectionStatus.PENDING,
        )
    ).first()
    if pending is not None:
        raise AttendanceError("This record already has a pending correction.")

    correction = AttendanceCorrection(
        record_id=record_id,
        requested_by=requested_by,
        reason=reason.strip(),
        original_check_in=record.check_in,
        original_check_out=record.check_out,
        requested_check_in=requested_check_in,
        requested_check_out=requested_check_out,
    )
    db.add(correction)
    db.flush()

    emp = db.get(Employee, record.employee_id)
    notification_service.notify_permission_holders(
        db,
        "correction",
        "review",
        "correction.pending",
        f"Correction requested: {emp.employee_code} {record.work_date.isoformat()}",
        body=reason.strip(),
        data={"correction_id": correction.id, "record_id": record_id},
        exclude_user_id=requested_by,
    )
    audit_service.log(
        db,
        requested_by,
        "correction.request",
        "attendance_correction",
        correction.id,
        {"record_id": record_id},
    )
    db.commit()
    return correction


def review_correction(
    db: Session,
    correction: AttendanceCorrection,
    reviewer_id: int,
    approve: bool,
    note: str | None = None,
    ip: str | None = None,
) -> AttendanceCorrection:
    if correction.status != CorrectionStatus.PENDING:
        raise AttendanceError("This correction was already reviewed.")
    if correction.requested_by == reviewer_id:
        raise AttendanceError("You cannot review your own correction request.")

    record = db.get(AttendanceRecord, correction.record_id)
    if approve:
        new_in = correction.requested_check_in or record.check_in
        new_out = correction.requested_check_out or record.check_out
        if new_in and new_out and as_utc(new_out) <= as_utc(new_in):
            raise AttendanceError(
                "Check-out must be after check-in (the record changed since the request)."
            )
        for kind, when in (
            (EventType.CHECK_IN, correction.requested_check_in),
            (EventType.CHECK_OUT, correction.requested_check_out),
        ):
            if when is not None:
                db.add(
                    AttendanceEvent(
                        employee_id=record.employee_id,
                        event_type=kind,
                        occurred_at=as_utc(when),
                        source=EventSource.CORRECTION,
                        created_by=reviewer_id,
                        record_id=record.id,
                    )
                )
        db.flush()
        recompute_record(db, record)

    correction.status = (
        CorrectionStatus.APPROVED if approve else CorrectionStatus.REJECTED
    )
    correction.reviewed_by = reviewer_id
    correction.reviewed_at = utcnow()
    correction.decision_note = note

    if correction.requested_by:
        notification_service.notify_user(
            db,
            correction.requested_by,
            "correction.reviewed",
            f"Your correction was {'approved' if approve else 'rejected'}",
            body=note,
            data={"correction_id": correction.id, "record_id": record.id},
        )
    audit_service.log(
        db,
        reviewer_id,
        "correction.approve" if approve else "correction.reject",
        "attendance_correction",
        correction.id,
        {"record_id": record.id},
        ip,
    )
    db.commit()
    return correction


# ------------------------------------------------------------------ nightly job
def generate_daily_records(
    db: Session, work_date: date, now: datetime | None = None
) -> dict[str, int]:
    """Create the rows nobody punched for (absent / day_off / holiday / on_leave) and close open days.

    Only days whose shift has ended are touched, so it is safe to run for 'today' and 'yesterday'
    repeatedly. Employees with no shift assigned are skipped (nothing to compare against).
    """
    now = now or utcnow()
    tz = settings.tzinfo
    counts: dict[str, int] = defaultdict(int)

    employed = and_(
        or_(Employee.hired_on.is_(None), Employee.hired_on <= work_date),
        or_(Employee.terminated_on.is_(None), Employee.terminated_on >= work_date),
    )
    employees = list(
        db.scalars(
            select(Employee).where(
                employed,
                or_(Employee.active.is_(True), Employee.terminated_on.is_not(None)),
            )
        )
    )

    shift_by_emp: dict[int, Shift] = {}
    for emp_id, shift in db.execute(
        select(EmployeeShift.employee_id, Shift)
        .join(Shift, Shift.id == EmployeeShift.shift_id)
        .where(
            EmployeeShift.from_date <= work_date,
            or_(EmployeeShift.to_date.is_(None), EmployeeShift.to_date >= work_date),
        )
        .order_by(EmployeeShift.from_date)
    ):
        shift_by_emp[emp_id] = shift  # later from_date overrides earlier

    records = {
        r.employee_id: r
        for r in db.scalars(
            select(AttendanceRecord).where(AttendanceRecord.work_date == work_date)
        )
    }
    holiday = db.scalars(
        select(Holiday).where(Holiday.holiday_date == work_date)
    ).first()
    leaves = {}
    for lv in db.scalars(
        select(LeaveRequest).where(
            LeaveRequest.status == LeaveStatus.APPROVED,
            LeaveRequest.start_time.is_(None),
            LeaveRequest.start_date <= work_date,
            LeaveRequest.end_date >= work_date,
        )
    ):
        leaves[lv.employee_id] = lv

    day_end = datetime.combine(
        work_date + timedelta(days=1), datetime.min.time(), tzinfo=tz
    )
    for emp in employees:
        shift = shift_by_emp.get(emp.id)
        closed = now >= (shift_window(shift, work_date)[1] if shift else day_end)
        record = records.get(emp.id)

        if record is not None:
            if (
                closed
                and record.check_in
                and not record.check_out
                and record.status != RecordStatus.INCOMPLETE
            ):
                record.status = RecordStatus.INCOMPLETE
                record.worked_minutes = None
                counts["incomplete"] += 1
            continue
        if shift is None:
            counts["skipped_no_shift"] += 1
            continue
        if not closed:
            counts["skipped_day_open"] += 1
            continue

        if not is_working_day(shift, work_date):
            status = RecordStatus.DAY_OFF
        elif holiday is not None:
            status = RecordStatus.HOLIDAY
        elif emp.id in leaves:
            status = RecordStatus.ON_LEAVE
        else:
            status = RecordStatus.ABSENT
        db.add(
            AttendanceRecord(
                employee_id=emp.id,
                work_date=work_date,
                shift_id=shift.id,
                status=status,
                leave_request_id=leaves[emp.id].id
                if status == RecordStatus.ON_LEAVE
                else None,
            )
        )
        counts[status.value] += 1

    db.commit()
    return dict(counts)


def run_nightly(db: Session, now: datetime | None = None) -> dict[str, dict[str, int]]:
    """Process yesterday (night shifts that ended this morning) and today."""
    now = now or utcnow()
    today = to_local(now).date()
    return {
        d.isoformat(): generate_daily_records(db, d, now)
        for d in (today - timedelta(days=1), today)
    }
