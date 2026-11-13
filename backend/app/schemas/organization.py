from datetime import date
from datetime import datetime

from pydantic import Field

from app.schemas.common import InputModel, OutputModel, UpdateModel, text

__all__ = ["HolidayCreate", "HolidayUpdate", "HolidayOut", "Holiday"]


class HolidayCreate(InputModel):
    holiday_date: date
    name: text(1, 200)
    is_half_day: bool = False


class HolidayUpdate(UpdateModel):
    non_nullable = frozenset({"holiday_date", "name", "is_half_day"})
    holiday_date: date | None = None
    name: text(1, 200) | None = None
    is_half_day: bool | None = None


class HolidayOut(OutputModel):
    id: int
    holiday_date: date
    name: str
    is_half_day: bool


Holiday = HolidayOut
