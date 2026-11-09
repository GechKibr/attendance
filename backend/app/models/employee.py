from typing import Annotated, Self

from fastapi import Form
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)
from app.models.department import DepartmentResponse
from app.models.position import PositionResponse

EmployeeCode = Annotated[str, Field(min_length=1, max_length=50)]
PersonName = Annotated[str, Field(min_length=1, max_length=100)]


class EmployeeCreate(BaseModel):
    """Validate data when creating a new employee."""

    employee_code: EmployeeCode
    first_name: PersonName
    last_name: PersonName
    email: EmailStr
    phone: str | None = Field(default=None, max_length=30)
    department_id: int = Field(gt=0)
    position_id: int | None = Field(default=None, gt=0)

    @field_validator(
        "employee_code",
        "first_name",
        "last_name",
        mode="before",
    )
    @classmethod
    def strip_strings(cls, value):
        if isinstance(value, str):
            value = value.strip()
        return value

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_phone(cls, value):
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value

    @classmethod
    def as_form(
        cls,
        employee_code: Annotated[str, Form()],
        first_name: Annotated[str, Form()],
        last_name: Annotated[str, Form()],
        email: Annotated[EmailStr, Form()],
        department_id: Annotated[int, Form()],
        phone: Annotated[str | None, Form()] = None,
        position_id: Annotated[int | None, Form()] = None,
    ) -> Self:
        return cls(
            employee_code=employee_code,
            first_name=first_name,
            last_name=last_name,
            email=email,
            department_id=department_id,
            phone=phone,
            position_id=position_id,
        )


class EmployeeUpdate(BaseModel):
    """Partial employee update. Unspecified fields remain unchanged."""

    employee_code: EmployeeCode | None = None
    first_name: PersonName | None = None
    last_name: PersonName | None = None
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    department_id: int | None = Field(default=None, gt=0)
    position_id: int | None = Field(default=None, gt=0)
    active: bool | None = None

    @field_validator(
        "employee_code",
        "first_name",
        "last_name",
        "phone",
        mode="before",
    )
    @classmethod
    def strip_optional_strings(cls, value):
        if isinstance(value, str):
            value = value.strip()
        return value

    @model_validator(mode="after")
    def validate_not_empty(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")
        return self


class EmployeeResponse(BaseModel):
    """Public employee information."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_code: str
    first_name: str
    last_name: str
    email: EmailStr
    phone: str | None
    department_id: int
    position_id: int | None
    active: bool

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


class EmployeeDetailResponse(EmployeeResponse):
    department: DepartmentResponse | None = None
    position: PositionResponse | None = None