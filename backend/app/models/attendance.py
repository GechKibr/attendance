from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


AttendanceStatus = Literal[
    "present",
    "late",
    "absent",
    "half_day",
    "on_leave",
]


class AttendanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    work_date: date
    check_in: datetime | None = None
    check_out: datetime | None = None
    status: AttendanceStatus
    match_score: float | None = Field(default=None, ge=-1, le=1)

class AttendanceDayResponse(BaseModel):
    day: date
    records: list[AttendanceResponse] = Field(default_factory=list)
    absent_employee_ids: list[int] = Field(default_factory=list)


class AttendanceSummaryResponse(BaseModel):
    date_from: date
    date_to: date
    total_employees: int
    present_count: int
    absent_count: int
    late_count: int
    on_leave_count: int