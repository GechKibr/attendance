from datetime import date, datetime

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse

from app.core.deps import DbSession, require_permission
from app.schemas.report import (
    AttendanceSummaryOut,
    MonthlyReportQuery,
    PresentEmployeeOut,
    ReportQuery,
    ScanQualityReportOut,
)
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/daily")
def daily_report(
    db: DbSession,
    work_date: date,
    department_id: int | None = None,
    _: object = Depends(require_permission("report", "read")),
):
    return report_service.daily_report(db, work_date, department_id)


@router.get("/daily/summary", response_model=AttendanceSummaryOut)
def daily_summary(
    db: DbSession,
    work_date: date,
    department_id: int | None = None,
    _: object = Depends(require_permission("report", "read")),
):
    result = report_service.daily_summary(db, work_date, department_id)
    return AttendanceSummaryOut(
        start_date=work_date,
        end_date=work_date,
        total_records=result.get("total", 0),
        by_status={
            key: value
            for key, value in result.items()
            if key not in {"total", "present"}
        },
        total_worked_minutes=0,
        total_late_minutes=0,
        total_overtime_minutes=0,
    )


@router.get("/employee/{employee_id}")
def employee_report(
    db: DbSession,
    employee_id: int,
    query: ReportQuery = Depends(),
    _: object = Depends(require_permission("report", "read")),
):
    return report_service.employee_report(
        db, employee_id, query.start_date, query.end_date
    )


@router.get("/monthly")
def monthly_report(
    db: DbSession,
    query: MonthlyReportQuery = Depends(),
    _: object = Depends(require_permission("report", "read")),
):
    return report_service.monthly_summary(
        db, query.year, query.month, query.department_id
    )


@router.get("/present-now", response_model=list[PresentEmployeeOut])
def present_now(
    db: DbSession, _: object = Depends(require_permission("report", "read"))
):
    return [
        {
            "employee_id": row["employee_id"],
            "employee_code": row["employee_code"],
            "full_name": row["employee_name"],
            "check_in": row["check_in"],
            "check_out": row["check_out"],
        }
        for row in report_service.present_now(db)
    ]


@router.get("/scan-quality", response_model=ScanQualityReportOut)
def scan_quality(
    db: DbSession,
    since: datetime,
    until: datetime | None = None,
    _: object = Depends(require_permission("report", "read")),
):
    result = report_service.scan_quality_report(db, since, until)
    return ScanQualityReportOut(
        since=since,
        until=until or datetime.now(since.tzinfo),
        total_scans=result.get("total", 0),
        by_result=result.get("by_result", {}),
        average_score=result.get("success_scores", {}).get("avg"),
        average_quality_score=None,
        average_processing_ms=None,
    )


@router.get("/daily.csv", response_class=PlainTextResponse)
def daily_csv(
    db: DbSession,
    work_date: date,
    department_id: int | None = None,
    _: object = Depends(require_permission("report", "export")),
):
    rows = report_service.daily_report(db, work_date, department_id)
    return report_service.to_csv(rows)
