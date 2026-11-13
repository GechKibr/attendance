from datetime import datetime
from typing import Any

from pydantic import model_validator

from app.schemas.common import Id, OutputModel, PageParams, check_datetime_range

__all__ = ["AuditLogOut", "AuditLogQuery"]


class AuditLogOut(OutputModel):
    id: int
    user_id: int | None
    action: str
    entity_type: str
    entity_id: str | None
    details: dict[str, Any] | None
    ip_address: str | None
    created_at: datetime


class AuditLogQuery(PageParams):
    user_id: Id | None = None
    action: str | None = None
    entity_type: str | None = None
    since: datetime | None = None
    until: datetime | None = None

    @model_validator(mode="after")
    def _range(self):
        check_datetime_range(self.since, self.until)
        return self
