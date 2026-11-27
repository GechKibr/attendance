from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CertificateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    title: str
    category: str | None
    issuer: str | None
    certificate_number: str | None
    issue_date: date
    expiry_date: date | None
    notes: str | None
    file_name: str
    content_type: str
    file_size: int
    status: str  # valid | expiring | expired
    uploaded_by: int | None
    created_at: datetime
    updated_at: datetime


class CertificateUpdate(BaseModel):
    """Metadata only. To replace the file, delete and upload again."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, max_length=60)
    issuer: str | None = Field(default=None, max_length=200)
    certificate_number: str | None = Field(default=None, max_length=100)
    issue_date: date | None = None
    expiry_date: date | None = None
    notes: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _dates(self):
        if self.issue_date and self.expiry_date and self.expiry_date < self.issue_date:
            raise ValueError("expiry_date cannot be before issue_date")
        return self
