from datetime import date, datetime, time

from pydantic import Field, field_validator, model_validator

from app.schemas.common import Id, InputModel, OutputModel, UpdateModel, text

__all__ = [
    "EmployeeShift",
    "EmployeeShiftCreate",
    "EmployeeShiftOut",
    "EmployeeShiftUpdate",
    "ShiftCreate",
    "ShiftOut",
    "ShiftResponse",
    "ShiftUpdate",
]


def _working_days(value: list[int]) -> list[int]:
    if (
        not value
        or len(value) != len(set(value))
        or any(day not in range(7) for day in value)
    ):
        raise ValueError("working_days must contain unique values from 0 to 6.")
    return value


class ShiftCreate(InputModel):
    name: text(1, 100)
    start_time: time
    end_time: time
    grace_minutes: int = Field(15, ge=0, le=1440)
    min_full_day_minutes: int | None = Field(None, ge=0, le=1440)
    break_minutes: int = Field(0, ge=0, le=1440)
    working_days: list[int] = Field(
        default_factory=lambda: [0, 1, 2, 3, 4], max_length=7
    )
    active: bool = True

    _validate_working_days = field_validator("working_days")(_working_days)


class ShiftUpdate(UpdateModel):
    non_nullable = frozenset(
        {
            "name",
            "start_time",
            "end_time",
            "grace_minutes",
            "break_minutes",
            "working_days",
            "active",
        }
    )
    name: text(1, 100) | None = None
    start_time: time | None = None
    end_time: time | None = None
    grace_minutes: int | None = Field(None, ge=0, le=1440)
    min_full_day_minutes: int | None = Field(None, ge=0, le=1440)
    break_minutes: int | None = Field(None, ge=0, le=1440)
    working_days: list[int] | None = Field(None, max_length=7)
    active: bool | None = None

    _validate_working_days = field_validator("working_days")(_working_days)


class ShiftOut(OutputModel):
    id: int
    name: str
    start_time: time
    end_time: time
    grace_minutes: int
    min_full_day_minutes: int | None
    break_minutes: int
    working_days: list[int]
    active: bool
    created_at: datetime
    updated_at: datetime
    crosses_midnight: bool = False


ShiftResponse = ShiftOut
Shift = ShiftOut


class EmployeeShiftCreate(InputModel):
    employee_id: Id
    shift_id: Id
    from_date: date
    to_date: date | None = None

    @model_validator(mode="after")
    def _valid_dates(self):
        if self.to_date and self.to_date < self.from_date:
            raise ValueError("to_date cannot be before from_date.")
        return self


class EmployeeShiftUpdate(UpdateModel):
    non_nullable = frozenset({"shift_id", "from_date"})
    shift_id: Id | None = None
    from_date: date | None = None
    to_date: date | None = None


class EmployeeShiftOut(OutputModel):
    id: int
    employee_id: int
    shift_id: int
    from_date: date
    to_date: date | None


EmployeeShift = EmployeeShiftOut
