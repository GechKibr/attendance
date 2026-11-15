from datetime import datetime

from app.schemas.common import InputModel, OutputModel, UpdateModel, optional_text, text

__all__ = ["Position", "PositionCreate", "PositionOut", "PositionUpdate"]


class PositionCreate(InputModel):
    title: text(1, 100)
    description: optional_text(500) = None


class PositionUpdate(UpdateModel):
    non_nullable = frozenset({"title"})
    title: text(1, 100) | None = None
    description: optional_text(500) = None


class PositionOut(OutputModel):
    id: int
    title: str
    description: str | None
    created_at: datetime
    updated_at: datetime


Position = PositionOut
