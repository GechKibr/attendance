from datetime import date, datetime

from pydantic import Field, model_validator

from app.models.enums import (
    CorrectionStatus,
    EventSource,
    EventType,
    RecordStatus,
    ScanResult,
    SessionType,
)
from app.schemas.common import (
    Base64Image,
    Id,
    IdempotencyKey,
    InputModel,
    Note500,
    OutputModel,
    PageParams,
    Reason1000,
    check_date_range,
    not_in_future,
)
from app.schemas.employee import EmployeeBrief

__all__ = [
    "AttendanceCorrectionCreate",
    "AttendanceCorrectionOut",
    "AttendanceCorrectionReview",
    "AttendanceDayResponse",
    "AttendanceEventOut",
    "AttendanceQuery",
    "AttendanceRecordOut",
    "AttendanceResponse",
    "DailySessionSummaryOut",
    "ScanLogOut",
    "ScanRequest",
    "ScanResponse",
    "SessionInfoOut",
]


class ScanRequest(InputModel):
    frames: list[Base64Image] = Field(min_length=1, max_length=10)
    request_id: IdempotencyKey | None = None
    client_event_id: IdempotencyKey | None = None
    action: EventType | None = None
    occurred_at: datetime | None = None
    session_type: SessionType | None = None  # optional override for the session

    @model_validator(mode="after")
    def _time_is_valid(self):
        if self.occurred_at is not None:
            not_in_future(self.occurred_at)
        return self


class ScanResponse(OutputModel):
    result: ScanResult
    message: str | None = None
    employee_id: int | None = None
    action: EventType | None = None
    score: float | None = Field(None, ge=-1, le=1)
    scan_log_id: int | None = None
    event_id: int | None = None
    record_id: int | None = None
    session_type: SessionType | None = None


class AttendanceEventOut(OutputModel):
    id: int
    employee_id: int
    event_type: EventType
    occurred_at: datetime
    source: EventSource
    device_id: int | None
    scan_log_id: int | None
    record_id: int | None
    match_score: float | None = Field(None, ge=-1, le=1)
    created_by: int | None
    client_event_id: str | None
    received_at: datetime


class AttendanceRecordOut(OutputModel):
    id: int
    employee_id: int
    work_date: date
    session_type: SessionType | None = None
    shift_id: int | None
    leave_request_id: int | None
    check_in: datetime | None
    check_out: datetime | None
    status: RecordStatus
    late_minutes: int = Field(ge=0)
    early_leave_minutes: int = Field(ge=0)
    worked_minutes: int | None = Field(None, ge=0)
    overtime_minutes: int = Field(ge=0)
    check_in_score: float | None = Field(None, ge=-1, le=1)
    check_out_score: float | None = Field(None, ge=-1, le=1)
    notes: str | None
    created_at: datetime
    updated_at: datetime
    employee: EmployeeBrief | None = None


AttendanceResponse = AttendanceRecordOut
AttendanceDayResponse = AttendanceRecordOut


class SessionSummaryOut(OutputModel):
    """Summary for one session (morning or afternoon) on a given day."""

    record_id: int | None
    check_in: datetime | None
    check_out: datetime | None
    status: str
    late_minutes: int
    early_leave_minutes: int
    worked_minutes: int | None
    overtime_minutes: int
    scheduled_start: str | None
    scheduled_end: str | None


class DailySessionSummaryOut(OutputModel):
    """Combined daily view: both sessions + totals."""

    employee_id: int
    work_date: date
    morning: SessionSummaryOut
    afternoon: SessionSummaryOut
    total_worked_minutes: int
    overall_status: str
    lunch_break_minutes: int


class SessionInfoOut(OutputModel):
    """Current active session info for the kiosk / frontend display."""

    session_type: str
    start: str
    end: str
    is_active: bool


class AttendanceQuery(PageParams):
    employee_id: Id | None = None
    start_date: date | None = None
    end_date: date | None = None
    status: RecordStatus | None = None
    session_type: SessionType | None = None

    @model_validator(mode="after")
    def _range(self):
        check_date_range(self.start_date, self.end_date, what="Attendance range")
        return self


class AttendanceCorrectionCreate(InputModel):
    requested_check_in: datetime | None = None
    requested_check_out: datetime | None = None
    reason: Reason1000

    @model_validator(mode="after")
    def _valid_values(self):
        if self.requested_check_in is None and self.requested_check_out is None:
            raise ValueError("Request a new check-in time, check-out time, or both.")
        if (
            self.requested_check_in
            and self.requested_check_out
            and self.requested_check_out <= self.requested_check_in
        ):
            raise ValueError("requested_check_out must be after requested_check_in.")
        for value in (self.requested_check_in, self.requested_check_out):
            if value is not None:
                not_in_future(value)
        return self


class AttendanceCorrectionReview(InputModel):
    approved: bool
    decision_note: Note500 | None = None

    @model_validator(mode="after")
    def _note_on_rejection(self):
        if not self.approved and self.decision_note is None:
            raise ValueError("decision_note is required when rejecting a correction.")
        return self


class AttendanceCorrectionOut(OutputModel):
    id: int
    record_id: int
    original_check_in: datetime | None
    original_check_out: datetime | None
    requested_check_in: datetime | None
    requested_check_out: datetime | None
    reason: str
    status: CorrectionStatus
    requested_by: int | None
    requested_at: datetime
    reviewed_by: int | None
    reviewed_at: datetime | None
    decision_note: str | None


class ScanLogOut(OutputModel):
    id: int
    scanned_at: datetime
    device_id: int | None
    matched_employee_id: int | None
    score: float | None
    second_best_score: float | None
    liveness_score: float | None
    quality_score: float | None
    threshold_used: float | None
    processing_ms: int | None
    action: EventType | None
    result: ScanResult
    message: str | None
    request_id: str | None


AttendanceRecord = AttendanceRecordOut
AttendanceCorrection = AttendanceCorrectionOut
ScanLog = ScanLogOut
