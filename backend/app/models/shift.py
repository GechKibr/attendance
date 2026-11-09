from datetime import date, time

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class ShiftCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)

    start_time: time
    end_time: time

    grace_minutes: int = Field(default=15, ge=0, le=1440)

    working_days: list[int] = Field(
        default_factory=lambda: [0, 1, 2, 3, 4],
        min_length=1,
        max_length=7,
    )

    @field_validator("working_days")
    @classmethod
    def validate_working_days(cls, days: list[int]):
        if any(day < 0 or day > 6 for day in days):
            raise ValueError(
                "Working days must be between 0 and 6."
            )

        if len(days) != len(set(days)):
            raise ValueError("Working days cannot contain duplicates.")

        return sorted(days)

    model_config = ConfigDict(str_strip_whitespace=True)


class ShiftUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    start_time: time | None = None
    end_time: time | None = None
    grace_minutes: int | None = Field(default=None, ge=0, le=1440)
    working_days: list[int] | None = Field(
        default=None,
        min_length=1,
        max_length=7,
    )

    @field_validator("working_days")
    @classmethod
    def validate_working_days(cls, days):
        if days is None:
            return days

        if any(day < 0 or day > 6 for day in days):
            raise ValueError("Working days must be between 0 and 6.")

        if len(days) != len(set(days)):
            raise ValueError("Working days cannot contain duplicates.")

        return sorted(days)


class ShiftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    start_time: time
    end_time: time
    grace_minutes: int
    working_days: list[int]


class ShiftAssignmentCreate(BaseModel):
    employee_id: int = Field(gt=0)
    shift_id: int = Field(gt=0)
    from_date: date
    to_date: date | None = None

    @model_validator(mode="after")
    def validate_assignment_dates(self):
        if self.to_date is not None and self.to_date < self.from_date:
            raise ValueError(
                "Assignment end date cannot be earlier than start date."
            )
        return self


class ShiftAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    employee_id: int
    shift_id: int
    from_date: date
    to_date: date | None