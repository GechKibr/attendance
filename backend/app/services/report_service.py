"""Read-only reporting queries for the dashboard, reports screen and exports.
Functions return plain dicts/lists so routers can serialize them directly."""

import csv
import io
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import as_utc, utcnow
from app.models.attendance_record import AttendanceRecord
from app.models.department import Department
from app.models.device import Device
from app.models.employee import Employee
from app.models.enums import RecordStatus, ScanResult
from app.models.scan_log import ScanLog
from app.models.shift import Shift
from app.services import attendance_service

MAX_OPEN_HOURS_NO_SHIFT = (
    16  # a punch outside any shift stops counting as 'in the building' after this
)
_PRESENT = (
    RecordStatus.ON_TIME,
    RecordStatus.LATE,
    RecordStatus.HALF_DAY,
    RecordStatus.INCOMPLETE,
)


def _row(rec: AttendanceRecord, emp: Employee, dept_name: str) -> dict:
    return {
        "record_id": rec.id,
        "work_date": rec.work_date,
        "session_type": rec.session_type.value if rec.session_type else None,
        "employee_id": emp.id,
        "employee_code": emp.employee_code,
        "employee_name": emp.full_name,
        "department": dept_name,
        "status": rec.status.value,
        "check_in": rec.check_in,
        "check_out": rec.check_out,
        "late_minutes": rec.late_minutes,
        "early_leave_minutes": rec.early_leave_minutes,
        "worked_minutes": rec.worked_minutes,
        "overtime_minutes": rec.overtime_minutes,
    }


def _base(db_stmt_filters, department_id):
    stmt = (
        select(AttendanceRecord, Employee, Department.name)
        .join(Employee, Employee.id == AttendanceRecord.employee_id)
        .join(Department, Department.id == Employee.department_id)
        .where(*db_stmt_filters)
    )
    if department_id is not None:
        stmt = stmt.where(Employee.department_id == department_id)
    return stmt


def daily_report(
    db: Session, work_date: date, department_id: int | None = None
) -> list[dict]:
    stmt = _base([AttendanceRecord.work_date == work_date], department_id).order_by(
        Employee.employee_code
    )
    return [_row(r, e, d) for r, e, d in db.execute(stmt)]


def daily_summary(
    db: Session, work_date: date, department_id: int | None = None
) -> dict:
    """Counts per status for one day (dashboard cards)."""
    counts = Counter(r["status"] for r in daily_report(db, work_date, department_id))
    result = {s.value: counts.get(s.value, 0) for s in RecordStatus}
    result["total"] = sum(counts.values())
    result["present"] = sum(counts.get(s.value, 0) for s in _PRESENT)
    return result


def employee_report(db: Session, employee_id: int, start: date, end: date) -> dict:
    stmt = _base(
        [
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.work_date.between(start, end),
        ],
        None,
    ).order_by(AttendanceRecord.work_date)
    rows = [_row(r, e, d) for r, e, d in db.execute(stmt)]
    return {"rows": rows, "totals": _totals(rows)}


def _totals(rows: Iterable[dict]) -> dict:
    rows = list(rows)
    c = Counter(r["status"] for r in rows)
    return {
        **{s.value: c.get(s.value, 0) for s in RecordStatus},
        "days_present": sum(c.get(s.value, 0) for s in _PRESENT),
        "late_minutes": sum(r["late_minutes"] or 0 for r in rows),
        "early_leave_minutes": sum(r["early_leave_minutes"] or 0 for r in rows),
        "worked_minutes": sum(r["worked_minutes"] or 0 for r in rows),
        "overtime_minutes": sum(r["overtime_minutes"] or 0 for r in rows),
    }


def monthly_summary(
    db: Session, year: int, month: int, department_id: int | None = None
) -> list[dict]:
    """One row per employee with status counts and minute totals (payroll-ready)."""
    first = date(year, month, 1)
    last = (date(year + (month == 12), month % 12 + 1, 1)) - timedelta(days=1)
    stmt = _base(
        [AttendanceRecord.work_date.between(first, last)], department_id
    ).order_by(Employee.employee_code)
    grouped: dict[int, list[dict]] = defaultdict(list)
    for r, e, d in db.execute(stmt):
        grouped[e.id].append(_row(r, e, d))
    out = []
    for rows in grouped.values():
        head = rows[0]
        out.append(
            {
                "employee_id": head["employee_id"],
                "employee_code": head["employee_code"],
                "employee_name": head["employee_name"],
                "department": head["department"],
                **_totals(rows),
            }
        )
    return out


def present_now(db: Session, now: datetime | None = None) -> list[dict]:
    """Who is in the building: checked in, not checked out, and their shift has not long ended."""
    now = now or utcnow()
    today = attendance_service.to_local(now).date()
    stmt = _base(
        [
            AttendanceRecord.work_date.in_([today, today - timedelta(days=1)]),
            AttendanceRecord.check_in.is_not(None),
            AttendanceRecord.check_out.is_(None),
            AttendanceRecord.status != RecordStatus.INCOMPLETE,
        ],
        None,
    ).order_by(AttendanceRecord.check_in)
    out = []
    for rec, emp, dept in db.execute(stmt):
        shift = db.get(Shift, rec.shift_id) if rec.shift_id else None
        if shift is not None:
            _, end = attendance_service.shift_window(shift, rec.work_date)
            if now > end + attendance_service.LATE_MARGIN:
                continue
        elif now - as_utc(rec.check_in) > timedelta(hours=MAX_OPEN_HOURS_NO_SHIFT):
            continue
        out.append(_row(rec, emp, dept))
    return out


def scan_quality_report(
    db: Session, since: datetime, until: datetime | None = None
) -> dict:
    """Recognition health: result counts, per-device failures and score histograms for tuning
    face.match_threshold / face.match_margin."""
    until = until or utcnow()
    logs = list(
        db.scalars(
            select(ScanLog).where(
                ScanLog.scanned_at >= since, ScanLog.scanned_at < until
            )
        )
    )
    by_result = Counter(l.result.value for l in logs)

    device_names = dict(db.execute(select(Device.id, Device.name)).all())
    per_device: dict[str, Counter] = defaultdict(Counter)
    for l in logs:
        per_device[device_names.get(l.device_id, "unknown")][l.result.value] += 1

    def histogram(scores: list[float]) -> dict[str, int]:
        bins = Counter(
            f"{max(-1.0, min(0.9, int(s * 10) / 10 if s >= 0 else -0.1)):.1f}"
            for s in scores
        )
        return dict(sorted(bins.items(), key=lambda kv: float(kv[0])))

    ok = [
        l.score for l in logs if l.result == ScanResult.SUCCESS and l.score is not None
    ]
    unknown = [
        l.score
        for l in logs
        if l.result == ScanResult.UNKNOWN_FACE and l.score is not None
    ]
    seconds = [
        l.second_best_score
        for l in logs
        if l.result == ScanResult.SUCCESS and l.second_best_score is not None
    ]
    total = len(logs)
    return {
        "total": total,
        "success_rate": round(by_result.get("success", 0) / total, 4)
        if total
        else None,
        "by_result": dict(by_result),
        "by_device": {k: dict(v) for k, v in per_device.items()},
        "success_scores": {
            "count": len(ok),
            "min": min(ok, default=None),
            "avg": round(sum(ok) / len(ok), 4) if ok else None,
            "histogram": histogram(ok),
        },
        "unknown_scores": {
            "count": len(unknown),
            "max": max(unknown, default=None),
            "histogram": histogram(unknown),
        },
        "avg_runner_up_score": round(sum(seconds) / len(seconds), 4)
        if seconds
        else None,
    }


def to_csv(rows: Sequence[dict], columns: Sequence[str] | None = None) -> str:
    """CSV text; datetimes are written in the organization time zone."""
    if not rows:
        return ""
    columns = list(columns or rows[0].keys())
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(columns)
    for row in rows:
        writer.writerow(
            [
                attendance_service.to_local(v).isoformat(timespec="seconds")
                if isinstance(v, datetime)
                else ("" if v is None else v)
                for v in (row.get(c) for c in columns)
            ]
        )
    return buf.getvalue()
