from datetime import datetime

from app.schemas.common import InputModel, OutputModel, UpdateModel, optional_text, text

__all__ = ["Department", "DepartmentCreate", "DepartmentOut", "DepartmentUpdate"]


class DepartmentCreate(InputModel):
    name: text(1, 100)
    description: optional_text(500) = None
    active: bool = True


class DepartmentUpdate(UpdateModel):
    non_nullable = frozenset({"name", "active"})
    name: text(1, 100) | None = None
    description: optional_text(500) = None
    active: bool | None = None


class DepartmentOut(OutputModel):
    id: int
    name: str
    description: str | None
    active: bool
    created_at: datetime
    updated_at: datetime


Department = DepartmentOut
