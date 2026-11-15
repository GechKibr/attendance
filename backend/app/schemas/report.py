from datetime import date, datetime

from pydantic import Field, model_validator

from app.models.enums import RecordStatus, ScanResult
from app.schemas.common import Id, InputModel, OutputModel, check_date_range

__all__ = [
    "AttendanceSummaryOut",
    "MonthlyReportQuery",
    "PresentEmployeeOut",
    "ReportQuery",
    "ScanQualityReportOut",
]


class ReportQuery(InputModel):
    employee_id: Id | None = None
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def _range(self):
        check_date_range(self.start_date, self.end_date, 366, "Report range")
        return self


class MonthlyReportQuery(InputModel):
    year: int = Field(ge=1950, le=2100)
    month: int = Field(ge=1, le=12)
    department_id: Id | None = None


class AttendanceSummaryOut(OutputModel):
    start_date: date
    end_date: date
    total_records: int = Field(ge=0)
    by_status: dict[RecordStatus, int]
    total_worked_minutes: int = Field(ge=0)
    total_late_minutes: int = Field(ge=0)
    total_overtime_minutes: int = Field(ge=0)


class ScanQualityReportOut(OutputModel):
    since: datetime
    until: datetime
    total_scans: int = Field(ge=0)
    by_result: dict[ScanResult, int]
    average_score: float | None = None
    average_quality_score: float | None = None
    average_processing_ms: float | None = None


class PresentEmployeeOut(OutputModel):
    employee_id: int
    employee_code: str
    full_name: str
    check_in: datetime
    check_out: datetime | None
