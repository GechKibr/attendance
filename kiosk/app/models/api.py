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

    @property
    def severity(self) -> str:
        """One of: success, info, warning (retryable), error."""
        return _SEVERITY[self]

    @property
    def default_message(self) -> str:
        return _MESSAGES[self]


_SEVERITY = {
    ScanResult.SUCCESS: "success",
    ScanResult.DUPLICATE: "info",
    ScanResult.NO_FACE: "warning",
    ScanResult.LOW_QUALITY: "warning",
    ScanResult.LIVENESS_FAILED: "warning",
    ScanResult.AMBIGUOUS_MATCH: "warning",
    ScanResult.UNKNOWN_FACE: "error",
    ScanResult.INACTIVE_EMPLOYEE: "error",
    ScanResult.ERROR: "error",
}

_MESSAGES = {
    ScanResult.SUCCESS: "Attendance recorded.",
    ScanResult.NO_FACE: "No face detected. Look at the camera and try again.",
    ScanResult.LOW_QUALITY: "Image quality too low. Check the lighting and try again.",
    ScanResult.LIVENESS_FAILED: "Liveness check failed. Please try again.",
    ScanResult.UNKNOWN_FACE: "Face not recognized.",
    ScanResult.AMBIGUOUS_MATCH: "Could not identify you clearly. Please try again.",
    ScanResult.DUPLICATE: "Already recorded a moment ago.",
    ScanResult.INACTIVE_EMPLOYEE: "This employee account is inactive.",
    ScanResult.ERROR: "Something went wrong. Please try again.",
}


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
    session_type: str | None = None


class HeartbeatResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int
    device_id: int
    received_at: str


class SessionInfo(BaseModel):
    """Locally-computed session state (not fetched from the backend)."""

    model_config = ConfigDict(extra="ignore")

    session_type: str
    start: str
    end: str
    is_active: bool


class DeviceStatus(BaseModel):
    """Subset of the backend device record relevant to the kiosk UI."""

    model_config = ConfigDict(extra="ignore")

    active: bool
    name: str | None = None
