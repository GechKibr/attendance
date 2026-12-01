"""Attendance rules: two daily sessions (morning / afternoon), independent check-in and
check-out, session-aware late / early / worked / status calculation, corrections and the
nightly job.

Model
-----
attendance_events  — immutable raw punches (source of truth)
attendance_records — one row per (employee, work_date, session_type); derived from events by
                     recompute_record().  Corrections add CORRECTION events that override raw
                     ones so originals are never lost.

Sessions
--------
Two configurable sessions per day driven by system_settings:
  attendance.morning_start / morning_end   (default 08:30 – 12:00 std time)
  attendance.afternoon_start / afternoon_end (default 13:30 – 17:30 std time)
  attendance.grace_minutes                 (default 15)
  attendance.lunch_break_minutes           (default 90, excluded from total)

A punch belongs to the session whose window [start-EARLY_MARGIN, end+LATE_MARGIN] contains it.
If a punch falls in both (edge case at the boundary), the morning session wins for a check-in
and the afternoon session wins for a check-out.

Work day = the calendar day in the org timezone; no night-shift crossing-midnight logic needed
because sessions end well before midnight.

All stored times are UTC; session times are interpreted in settings.timezone.
"""

from collections import defaultdict
from dataclasses import dataclass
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
    SessionType,
)
from app.models.holiday import Holiday
from app.models.leave_request import LeaveRequest
from app.models.shift import Shift
from app.services import audit_service, notification_service, settings_service
from app.services.settings_service import SessionSchedule

# How far before / after a session's window a punch still belongs to it
EARLY_MARGIN = timedelta(hours=1)
LATE_MARGIN = timedelta(hours=2)

# Keep backwards-compatible shift margins for shift-based records
SHIFT_EARLY_MARGIN = timedelta(hours=3)
SHIFT_LATE_MARGIN = timedelta(hours=4)


class AttendanceError(Exception):
    """Business-rule violation; map to HTTP 400/409 in the API layer."""


# ------------------------------------------------------------------ time helpers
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
    """(start, end) of the shift for a work day, timezone-aware."""
    tz = settings.tzinfo
    start = datetime.combine(work_date, shift.start_time, tzinfo=tz)
    end_day = work_date + timedelta(days=1) if shift.crosses_midnight else work_date
    return start, datetime.combine(end_day, shift.end_time, tzinfo=tz)


def is_working_day(shift: Shift, day: date) -> bool:
    return day.weekday() in (shift.working_days or [])


# ------------------------------------------------------------------ session helpers
@dataclass(frozen=True)
class SessionWindow:
    session_type: SessionType
    start: datetime  # tz-aware, in org timezone
    end: datetime  # tz-aware, in org timezone


def session_windows(sched: SessionSchedule, work_date: date) -> list[SessionWindow]:
    """Return morning and afternoon windows as tz-aware datetimes for work_date."""
    tz = settings.tzinfo
    return [
        SessionWindow(
            SessionType.MORNING,
            datetime.combine(work_date, sched.morning_start, tzinfo=tz),
            datetime.combine(work_date, sched.morning_end, tzinfo=tz),
        ),
        SessionWindow(
            SessionType.AFTERNOON,
            datetime.combine(work_date, sched.afternoon_start, tzinfo=tz),
            datetime.combine(work_date, sched.afternoon_end, tzinfo=tz),
        ),
    ]


def resolve_session(
    db: Session,
    occurred_at: datetime,
    *,
    force_session: SessionType | None = None,
) -> tuple[date, SessionType]:
    """
    Given a punch time, return (work_date, session_type).

    Uses system_settings to determine window boundaries. If force_session is given,
    skip window matching and assign directly (used for manual punches).
    """
    local = to_local(occurred_at)
    work_date = local.date()
    sched = settings_service.session_schedule(db)

    if force_session is not None:
        return work_date, force_session

    windows = session_windows(sched, work_date)
    candidates = []
    for win in windows:
        if win.start - EARLY_MARGIN <= local <= win.end + LATE_MARGIN:
            candidates.append(win)

    if len(candidates) == 1:
        return work_date, candidates[0].session_type

    if len(candidates) > 1:
        # Tie-break: punches in the overlap lean towards morning for check-in,
        # afternoon for check-out; since we don't know the type yet, default morning.
        return work_date, SessionType.MORNING

    # Outside any session window — assign to nearest session
    morning_win, afternoon_win = windows[0], windows[1]
    dist_morning = min(
        abs((local - morning_win.start).total_seconds()),
        abs((local - morning_win.end).total_seconds()),
    )
    dist_afternoon = min(
        abs((local - afternoon_win.start).total_seconds()),
        abs((local - afternoon_win.end).total_seconds()),
    )
    return work_date, (
        SessionType.MORNING if dist_morning <= dist_afternoon else SessionType.AFTERNOON
    )


# ------------------------------------------------------------------ legacy shift resolution
def resolve_work_date(
    db: Session, employee_id: int, occurred_at: datetime
) -> tuple[date, Shift | None]:
    """Legacy shift-based work-date resolution (kept for shift-assigned employees)."""
    local = to_local(occurred_at)
    today = local.date()
    matches = []
    for work_date in (today, today - timedelta(days=1)):
        shift = get_shift_for_date(db, employee_id, work_date)
        if shift is None or not is_working_day(shift, work_date):
            continue
        start, end = shift_window(shift, work_date)
        if start - SHIFT_EARLY_MARGIN <= local <= end + SHIFT_LATE_MARGIN:
            matches.append((start, work_date, shift))
    if matches:
        _, work_date, shift = max(matches, key=lambda m: m[0])
        return work_date, shift
    return today, None


# ------------------------------------------------------------------ record helpers
def _get_record(
    db: Session, employee_id: int, work_date: date, session_type: SessionType | None
) -> AttendanceRecord | None:
    stmt = select(AttendanceRecord).where(
        AttendanceRecord.employee_id == employee_id,
        AttendanceRecord.work_date == work_date,
        AttendanceRecord.session_type == session_type,
    )
    return db.scalars(stmt).first()


def _get_or_create_record(
    db: Session,
    employee_id: int,
    work_date: date,
    session_type: SessionType | None,
    shift: Shift | None = None,
) -> AttendanceRecord:
    record = _get_record(db, employee_id, work_date, session_type)
    if record is not None:
        if record.shift_id is None and shift is not None:
            record.shift_id = shift.id
        return record
    try:
        with db.begin_nested():
            record = AttendanceRecord(
                employee_id=employee_id,
                work_date=work_date,
                session_type=session_type,
                shift_id=shift.id if shift else None,
            )
            db.add(record)
            db.flush()
    except IntegrityError:
        record = _get_record(db, employee_id, work_date, session_type)
    return record


def next_event_type(
    db: Session,
    employee_id: int,
    occurred_at: datetime,
    session_type: SessionType | None,
) -> EventType:
    """First scan of a session = check-in; any later scan = check-out."""
    work_date, _ = resolve_session(db, occurred_at)
    record = _get_record(db, employee_id, work_date, session_type)
    return (
        EventType.CHECK_IN
        if record is None or record.check_in is None
        else EventType.CHECK_OUT
    )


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
    force_session: SessionType | None = None,
) -> tuple[AttendanceEvent, AttendanceRecord, bool]:
    """Store a punch and update the session record.  Returns (event, record, created).

    Idempotent: same (device_id, client_event_id) → returns the existing event.
    Does NOT commit; caller commits.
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
    work_date, session_type = resolve_session(
        db, occurred_at, force_session=force_session
    )

    # Determine event type if not forced
    if event_type is None:
        record_check = _get_record(db, employee_id, work_date, session_type)
        event_type = (
            EventType.CHECK_IN
            if record_check is None or record_check.check_in is None
            else EventType.CHECK_OUT
        )

    record = _get_or_create_record(db, employee_id, work_date, session_type)
    event = AttendanceEvent(
        employee_id=employee_id,
        event_type=event_type,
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
    recompute_record(db, record)
    return event, record, True


def record_manual_punch(
    db: Session,
    employee_id: int,
    event_type: EventType,
    occurred_at: datetime,
    created_by: int,
    ip: str | None = None,
    force_session: SessionType | None = None,
) -> AttendanceEvent:
    """HR enters a punch by hand (camera failure, visitor day…). Audited."""
    if as_utc(occurred_at) > utcnow() + timedelta(minutes=5):
        raise AttendanceError("A punch cannot be in the future.")
    event, record, _ = record_punch(
        db,
        employee_id,
        occurred_at,
        event_type=event_type,
        source=EventSource.MANUAL,
        created_by=created_by,
        force_session=force_session,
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
            "session": record.session_type.value if record.session_type else None,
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
        ev_out = None  # check-out must come after check-in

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
    """Compute status, late_minutes, early_leave_minutes, worked_minutes, overtime_minutes.

    For session-based records (session_type is set) the schedule comes from system_settings.
    For legacy shift-based records the original shift-window logic is preserved.
    """
    record.late_minutes = record.early_leave_minutes = record.overtime_minutes = 0
    record.worked_minutes = None

    if record.check_in is None:
        record.status = RecordStatus.INCOMPLETE
        return

    cin = to_local(record.check_in)

    if record.session_type is not None:
        # ---- Two-session path ----
        sched = settings_service.session_schedule(db)
        wins = session_windows(sched, record.work_date)
        win = next((w for w in wins if w.session_type == record.session_type), None)

        if win is not None:
            grace = timedelta(minutes=sched.grace_minutes)
            if cin > win.start + grace:
                record.late_minutes = _minutes(cin - win.start)

        if record.check_out is None:
            record.status = (
                RecordStatus.LATE if record.late_minutes else RecordStatus.ON_TIME
            )
            return

        cout = to_local(record.check_out)
        worked = _minutes(cout - cin)

        if win is not None:
            record.early_leave_minutes = max(0, _minutes(win.end - cout))
            record.overtime_minutes = max(0, _minutes(cout - win.end))

        record.worked_minutes = worked

        # Half-day threshold: compare to half of the session's expected duration
        if win is not None:
            session_total = _minutes(win.end - win.start)
            threshold = session_total // 2
        else:
            threshold = (
                int(settings_service.get(db, "attendance.half_day_minutes")) // 2
            )

        if worked < threshold:
            record.status = RecordStatus.HALF_DAY
        else:
            record.status = (
                RecordStatus.LATE if record.late_minutes else RecordStatus.ON_TIME
            )
    else:
        # ---- Legacy shift-based path (unchanged) ----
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


# ------------------------------------------------------------------ daily summary helpers
def daily_session_summary(db: Session, employee_id: int, work_date: date) -> dict:
    """
    Return a combined daily summary for an employee: both sessions plus totals.
    Used by the /attendance/daily endpoint.
    """
    morning = _get_record(db, employee_id, work_date, SessionType.MORNING)
    afternoon = _get_record(db, employee_id, work_date, SessionType.AFTERNOON)

    sched = settings_service.session_schedule(db)
    wins = {w.session_type: w for w in session_windows(sched, work_date)}

    def session_dict(
        record: AttendanceRecord | None, win: SessionWindow | None
    ) -> dict:
        if record is None:
            return {
                "record_id": None,
                "check_in": None,
                "check_out": None,
                "status": "absent",
                "late_minutes": 0,
                "early_leave_minutes": 0,
                "worked_minutes": None,
                "overtime_minutes": 0,
                "scheduled_start": win.start.isoformat() if win else None,
                "scheduled_end": win.end.isoformat() if win else None,
            }
        return {
            "record_id": record.id,
            "check_in": record.check_in,
            "check_out": record.check_out,
            "status": record.status.value,
            "late_minutes": record.late_minutes,
            "early_leave_minutes": record.early_leave_minutes,
            "worked_minutes": record.worked_minutes,
            "overtime_minutes": record.overtime_minutes,
            "scheduled_start": wins[record.session_type].start.isoformat()
            if record.session_type and record.session_type in wins
            else None,
            "scheduled_end": wins[record.session_type].end.isoformat()
            if record.session_type and record.session_type in wins
            else None,
        }

    m_dict = session_dict(morning, wins.get(SessionType.MORNING))
    a_dict = session_dict(afternoon, wins.get(SessionType.AFTERNOON))

    total_worked = (m_dict["worked_minutes"] or 0) + (a_dict["worked_minutes"] or 0)

    # Determine overall day status
    statuses = {m_dict["status"], a_dict["status"]}
    if statuses == {"absent"}:
        overall = "absent"
    elif "absent" in statuses or "incomplete" in statuses:
        overall = "incomplete"
    elif "late" in statuses:
        overall = "late"
    elif "half_day" in statuses:
        overall = "half_day"
    else:
        overall = "on_time"

    return {
        "employee_id": employee_id,
        "work_date": work_date,
        "morning": m_dict,
        "afternoon": a_dict,
        "total_worked_minutes": total_worked,
        "overall_status": overall,
        "lunch_break_minutes": sched.lunch_break_minutes,
    }


def current_session_info(db: Session) -> dict:
    """
    Return which session is active right now (or upcoming), based on current org-tz time.
    Used by the kiosk / frontend to show the right session action.
    """
    now_local = to_local(utcnow())
    work_date = now_local.date()
    sched = settings_service.session_schedule(db)
    wins = session_windows(sched, work_date)

    for win in wins:
        if win.start - EARLY_MARGIN <= now_local <= win.end + LATE_MARGIN:
            return {
                "session_type": win.session_type.value,
                "start": win.start.isoformat(),
                "end": win.end.isoformat(),
                "is_active": win.start <= now_local <= win.end,
            }

    # Between sessions or outside all sessions
    future = [w for w in wins if now_local < w.start]
    if future:
        next_win = future[0]
        return {
            "session_type": next_win.session_type.value,
            "start": next_win.start.isoformat(),
            "end": next_win.end.isoformat(),
            "is_active": False,
        }

    # Day finished
    last = wins[-1]
    return {
        "session_type": last.session_type.value,
        "start": last.start.isoformat(),
        "end": last.end.isoformat(),
        "is_active": False,
    }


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
    session_label = f" ({record.session_type.value})" if record.session_type else ""
    notification_service.notify_permission_holders(
        db,
        "correction",
        "review",
        "correction.pending",
        f"Correction requested: {emp.employee_code} {record.work_date.isoformat()}{session_label}",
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
    """Create session records for employees who didn't punch
    (absent / day_off / holiday / on_leave) and close open sessions.

    Runs for BOTH morning and afternoon sessions independently.
    Safe to run multiple times and for 'today'.
    """
    now = now or utcnow()
    tz = settings.tzinfo
    sched = settings_service.session_schedule(db)
    wins = session_windows(sched, work_date)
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
        shift_by_emp[emp_id] = shift

    # Records keyed by (employee_id, session_type)
    existing_records: dict[tuple[int, SessionType | None], AttendanceRecord] = {
        (r.employee_id, r.session_type): r
        for r in db.scalars(
            select(AttendanceRecord).where(AttendanceRecord.work_date == work_date)
        )
    }

    holiday = db.scalars(
        select(Holiday).where(Holiday.holiday_date == work_date)
    ).first()

    leaves: dict[int, LeaveRequest] = {}
    for lv in db.scalars(
        select(LeaveRequest).where(
            LeaveRequest.status == LeaveStatus.APPROVED,
            LeaveRequest.start_time.is_(None),
            LeaveRequest.start_date <= work_date,
            LeaveRequest.end_date >= work_date,
        )
    ):
        leaves[lv.employee_id] = lv

    for session_win in wins:
        session_closed = now >= as_utc(session_win.end)

        for emp in employees:
            shift = shift_by_emp.get(emp.id)
            record = existing_records.get((emp.id, session_win.session_type))

            if record is not None:
                # Close open sessions that ended without a check-out
                if (
                    session_closed
                    and record.check_in is not None
                    and record.check_out is None
                    and record.status != RecordStatus.INCOMPLETE
                ):
                    record.status = RecordStatus.INCOMPLETE
                    record.worked_minutes = None
                    counts["incomplete"] += 1
                continue

            # Skip if session hasn't ended yet (don't create absent rows prematurely)
            if not session_closed:
                counts["skipped_session_open"] += 1
                continue

            # Determine what day this is
            is_work_day = shift is None or is_working_day(shift, work_date)
            if not is_work_day:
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
                    session_type=session_win.session_type,
                    shift_id=shift.id if shift else None,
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
    """Process yesterday and today."""
    now = now or utcnow()
    today = to_local(now).date()
    return {
        d.isoformat(): generate_daily_records(db, d, now)
        for d in (today - timedelta(days=1), today)
    }
