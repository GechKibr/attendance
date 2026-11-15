from datetime import datetime

from pydantic import Field

from app.models.enums import ConsentType, EnrollmentStatus
from app.schemas.common import Base64Image, Id, InputModel, Note500, OutputModel

__all__ = [
    "AttendanceSnapshotOut",
    "ConsentCreate",
    "ConsentOut",
    "EnrollmentFrameRequest",
    "EnrollmentReviewRequest",
    "EnrollmentSessionOut",
    "EnrollmentStartRequest",
    "EnrollmentSubmitRequest",
    "FaceTemplateOut",
]


class EnrollmentStartRequest(InputModel):
    employee_id: Id
    notes: Note500 | None = None


class EnrollmentFrameRequest(InputModel):
    image: Base64Image


class EnrollmentSubmitRequest(InputModel):
    notes: Note500 | None = None


class EnrollmentReviewRequest(InputModel):
    approved: bool
    notes: Note500 | None = None


class EnrollmentSessionOut(OutputModel):
    id: int
    employee_id: int
    status: EnrollmentStatus
    captured_count: int = Field(ge=0)
    started_by: int | None
    reviewed_by: int | None
    reviewed_at: datetime | None
    notes: str | None
    created_at: datetime
    completed_at: datetime | None


class FaceTemplateOut(OutputModel):
    id: int
    employee_id: int
    enrollment_session_id: int | None
    embedding_dim: int
    model_name: str
    model_version: str
    quality_score: float | None
    pose_label: str | None
    is_active: bool
    enrolled_by: int | None
    created_at: datetime


class ConsentCreate(InputModel):
    employee_id: Id
    consent_type: ConsentType
    policy_version: str
    document_ref: str | None = None


class ConsentOut(OutputModel):
    id: int
    employee_id: int
    consent_type: ConsentType
    policy_version: str
    granted_at: datetime
    withdrawn_at: datetime | None
    document_ref: str | None
    recorded_by: int | None
    is_active: bool = False


class AttendanceSnapshotOut(OutputModel):
    id: int
    event_id: int | None
    scan_log_id: int | None
    file_path: str
    content_type: str
    size_bytes: int | None
    expires_at: datetime
    created_at: datetime
