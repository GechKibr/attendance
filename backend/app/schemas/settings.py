from datetime import datetime
from typing import Any

from app.schemas.common import InputModel, OutputModel

__all__ = ["SettingDescriptionOut", "SettingOut", "SettingUpdate"]


class SettingUpdate(InputModel):
    value: Any


class SettingOut(OutputModel):
    key: str
    value: Any
    description: str | None
    updated_by: int | None
    updated_at: datetime


class SettingDescriptionOut(OutputModel):
    key: str
    value: Any
    default: Any
    description: str
    range: tuple[float, float] | None = None
