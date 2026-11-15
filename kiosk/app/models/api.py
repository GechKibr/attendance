from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class ScanResult(StrEnum):
    SUCCESS = "success"
    NO_FACE = "no_face"
    LOW_QUALITY = "low_quality"
    LIVENESS_FAILED = "liveness_failed"
    UNKNOWN_FACE = "unknown_face"
    AMBIGUOUS_MATCH = "ambiguous_match"
    DUPLICATE = "duplicate"
    INACTIVE_EMPLOYEE = "inactive_employee"
    ERROR = "error"


class ScanResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    result: ScanResult
    message: str | None = None
    employee_id: int | None = None
    action: str | None = None
    score: float | None = None
    scan_log_id: int | None = None
    event_id: int | None = None
    record_id: int | None = None


class HeartbeatResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    device_id: int
    received_at: str
