from typing import Annotated, Self

from fastapi import Form
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class EmployeeCreate(BaseModel):
    """Validated employee data submitted with an enrollment request."""

    employee_code: Annotated[str, Field(min_length=1, max_length=50)]
    full_name: Annotated[str, Field(min_length=1, max_length=200)]
    department: Annotated[str, Field(min_length=1, max_length=100)]
    email: EmailStr

    @classmethod
    def as_form(
        cls,
        employee_code: Annotated[
            str, Form(description="Unique employee code")
        ],
        full_name: Annotated[str, Form(description="Employee full name")],
        department: Annotated[str, Form(description="Employee department")],
        email: Annotated[EmailStr, Form(description="Employee email address")],
    ) -> Self:
        return cls(
            employee_code=employee_code,
            full_name=full_name,
            department=department,
            email=email,
        )


class EmployeeResponse(BaseModel):
    """Public representation of an enrolled employee."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_code: str
    full_name: str
    department: str
    email: EmailStr
    active: bool


class EmployeeUpdate(BaseModel):
    employee_code: Annotated[str, Field(min_length=1, max_length=50)]
    full_name: Annotated[str, Field(min_length=1, max_length=200)]
    department: Annotated[str, Field(min_length=1, max_length=100)]
    email: EmailStr

