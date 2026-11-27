from datetime import date, datetime

from fastapi import Form
from pydantic import EmailStr, Field, field_validator, model_validator

from app.schemas.common import (
    Id,
    InputModel,
    OutputModel,
    PersonName,
    Phone,
    UpdateModel,
    text,
)
from app.schemas.department import DepartmentOut
from app.schemas.position import PositionOut

__all__ = [
    "Employee",
    "EmployeeBrief",
    "EmployeeCreate",
    "EmployeeOut",
    "EmployeeResponse",
    "EmployeeUpdate",
]

EmployeeCode = text(1, 30, r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


from app.models.enums import Sex

NATIONAL_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9/-]*$"


def _blank_to_none(value):
    """'' and '   ' become None so optional fields are never stored as empty strings."""
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


class EmployeeCreate(InputModel):
    employee_code: EmployeeCode
    first_name: PersonName
    last_name: PersonName
    email: EmailStr
    phone: Phone | None = None
    department_id: Id
    position_id: Id | None = None
    active: bool = True
    hired_on: date | None = None
    terminated_on: date | None = None
    sex: Sex | None = None
    national_id: str | None = Field(
        default=None, min_length=5, max_length=30, pattern=NATIONAL_ID_PATTERN
    )
    incoming_org: str | None = Field(default=None, min_length=1, max_length=200)

    @model_validator(mode="after")
    def _valid_employment_dates(self):
        if self.hired_on and self.terminated_on and self.terminated_on < self.hired_on:
            raise ValueError("terminated_on cannot be before hired_on.")
        return self

    @field_validator("national_id", "incoming_org", mode="before")
    @classmethod
    def _clean(cls, value):
        return _blank_to_none(value)

    @field_validator("national_id")
    @classmethod
    def _upper_id(cls, value):
        return value.upper() if value else value

    @classmethod
    def as_form(
        cls,
        employee_code: str = Form(...),
        first_name: str = Form(...),
        last_name: str = Form(...),
        email: EmailStr = Form(...),
        phone: str | None = Form(None),
        department_id: int = Form(...),
        position_id: int | None = Form(None),
        active: bool = Form(True),
        hired_on: date | None = Form(None),
        terminated_on: date | None = Form(None),
    ) -> "EmployeeCreate":
        return cls(
            employee_code=employee_code,
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=phone,
            department_id=department_id,
            position_id=position_id,
            active=active,
            hired_on=hired_on,
            terminated_on=terminated_on,
        )


class EmployeeUpdate(UpdateModel):
    non_nullable = frozenset(
        {"employee_code", "first_name", "last_name", "email", "department_id", "active"}
    )
    employee_code: EmployeeCode | None = None
    first_name: PersonName | None = None
    last_name: PersonName | None = None
    email: EmailStr | None = None
    phone: Phone | None = None
    department_id: Id | None = None
    position_id: Id | None = None
    active: bool | None = None
    hired_on: date | None = None
    terminated_on: date | None = None
    sex: Sex | None = None
    national_id: str | None = Field(
        default=None, min_length=5, max_length=30, pattern=NATIONAL_ID_PATTERN
    )
    incoming_org: str | None = Field(default=None, min_length=1, max_length=200)

    @model_validator(mode="after")
    def _valid_employment_dates(self):
        if self.hired_on and self.terminated_on and self.terminated_on < self.hired_on:
            raise ValueError("terminated_on cannot be before hired_on.")
        return self

    @field_validator("national_id", "incoming_org", mode="before")
    @classmethod
    def _clean(cls, value):
        return _blank_to_none(value)

    @field_validator("national_id")
    @classmethod
    def _upper_id(cls, value):
        return value.upper() if value else value


class EmployeeBrief(OutputModel):
    id: int
    employee_code: str
    full_name: str
    active: bool


class EmployeeOut(OutputModel):
    id: int
    employee_code: str
    first_name: str
    last_name: str
    full_name: str
    email: EmailStr
    phone: str | None
    department_id: int
    position_id: int | None
    active: bool
    hired_on: date | None
    terminated_on: date | None
    created_at: datetime
    updated_at: datetime
    department: DepartmentOut | None = None
    position: PositionOut | None = None
    sex: Sex | None = None
    national_id: str | None = Field(
        default=None, min_length=5, max_length=30, pattern=NATIONAL_ID_PATTERN
    )
    incoming_org: str | None = Field(default=None, min_length=1, max_length=200)
    # Relative API path to retrieve the photo; None when no photo is stored.
    # Clients prefix with the API base URL. The raw filesystem path is never exposed.
    profile_photo_url: str | None = None


EmployeeResponse = EmployeeOut
Employee = EmployeeOut
