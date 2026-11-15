from datetime import date, datetime, time
from decimal import Decimal

from pydantic import Field, model_validator

from app.models.enums import LeaveStatus
from app.schemas.common import (
    Id,
    InputModel,
    Note500,
    OutputModel,
    Reason1000,
    UpdateModel,
    text,
)

__all__ = [
    "LeaveBalanceOut",
    "LeaveRequestCreate",
    "LeaveRequestOut",
    "LeaveRequestReview",
    "LeaveRequestUpdate",
    "LeaveTypeCreate",
    "LeaveTypeOut",
    "LeaveTypeUpdate",
]


class LeaveTypeCreate(InputModel):
    code: text(1, 20, r"^[A-Za-z][A-Za-z0-9_-]*$")
    name: text(1, 100)
    is_paid: bool = True
    is_hourly: bool = False
    requires_approval: bool = True
    annual_allowance_days: Decimal | None = Field(None, ge=0, le=9999, decimal_places=1)
    active: bool = True


class LeaveTypeUpdate(UpdateModel):
    non_nullable = frozenset(
        {"code", "name", "is_paid", "is_hourly", "requires_approval", "active"}
    )
    code: text(1, 20, r"^[A-Za-z][A-Za-z0-9_-]*$") | None = None
    name: text(1, 100) | None = None
    is_paid: bool | None = None
    is_hourly: bool | None = None
    requires_approval: bool | None = None
    annual_allowance_days: Decimal | None = Field(None, ge=0, le=9999, decimal_places=1)
    active: bool | None = None


class LeaveTypeOut(OutputModel):
    id: int
    code: str
    name: str
    is_paid: bool
    is_hourly: bool
    requires_approval: bool
    annual_allowance_days: Decimal | None
    active: bool


class LeaveRequestCreate(InputModel):
    employee_id: Id
    leave_type_id: Id
    start_date: date
    end_date: date
    start_time: time | None = None
    end_time: time | None = None
    days: Decimal = Field(gt=0, le=999, decimal_places=1)
    reason: Reason1000 | None = None

    @model_validator(mode="after")
    def _valid_request(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date.")
        if (self.start_time is None) != (self.end_time is None):
            raise ValueError("start_time and end_time must be provided together.")
        if self.start_time is not None and self.end_date != self.start_date:
            raise ValueError("Hourly leave must be limited to one date.")
        if self.start_time is not None and self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time.")
        return self


class LeaveRequestUpdate(UpdateModel):
    non_nullable = frozenset({"start_date", "end_date", "days"})
    start_date: date | None = None
    end_date: date | None = None
    start_time: time | None = None
    end_time: time | None = None
    days: Decimal | None = Field(None, gt=0, le=999, decimal_places=1)
    reason: Reason1000 | None = None


class LeaveRequestReview(InputModel):
    approved: bool
    decision_note: Note500 | None = None

    @model_validator(mode="after")
    def _note_on_rejection(self):
        if not self.approved and self.decision_note is None:
            raise ValueError(
                "decision_note is required when rejecting a leave request."
            )
        return self


class LeaveRequestOut(OutputModel):
    id: int
    employee_id: int
    leave_type_id: int
    start_date: date
    end_date: date
    start_time: time | None
    end_time: time | None
    days: Decimal
    reason: str | None
    status: LeaveStatus
    requested_by: int | None
    reviewed_by: int | None
    reviewed_at: datetime | None
    decision_note: str | None
    created_at: datetime
    leave_type: LeaveTypeOut | None = None


class LeaveBalanceOut(OutputModel):
    employee_id: int
    leave_type_id: int
    year: int
    allowance_days: Decimal | None
    used_days: Decimal
    remaining_days: Decimal | None
