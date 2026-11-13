from datetime import datetime
from typing import Any

from pydantic import Field, model_validator

from app.schemas.common import InputModel, OutputModel, text

__all__ = ["SettingUpdate", "SettingOut", "SettingDescriptionOut"]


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
