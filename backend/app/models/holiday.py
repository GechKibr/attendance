from datetime import date as date_type

from pydantic import BaseModel, ConfigDict, Field


class HolidayCreate(BaseModel):
    date: date_type
    name: str = Field(min_length=1, max_length=200)

    model_config = ConfigDict(str_strip_whitespace=True)


class HolidayUpdate(BaseModel):
    date: date_type | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)

    model_config = ConfigDict(str_strip_whitespace=True)


class HolidayResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    date: date_type
    name: str