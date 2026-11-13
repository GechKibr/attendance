from datetime import datetime
from typing import Any

from app.schemas.common import InputModel, OutputModel, PageParams

__all__ = ["NotificationOut", "NotificationQuery", "UnreadCountOut"]


class NotificationOut(OutputModel):
    id: int
    user_id: int
    type: str
    title: str
    body: str | None
    data: dict[str, Any] | None
    read_at: datetime | None
    created_at: datetime


class NotificationQuery(PageParams):
    unread_only: bool = False


class UnreadCountOut(OutputModel):
    unread_count: int
