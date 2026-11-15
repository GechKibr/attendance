from datetime import datetime

from pydantic import Field, model_validator

from app.schemas.common import (
    Id,
    IdList,
    InputModel,
    NewPassword,
    OutputModel,
    UpdateModel,
    text,
)
from app.schemas.role import RoleBrief

__all__ = ["UserBrief", "UserCreate", "UserOut", "UserUpdate"]

Username = text(3, 100, r"^[A-Za-z0-9][A-Za-z0-9._@-]*$")


def _password_must_not_contain_username(username: str, password) -> None:
    if password is not None and username.lower() in password.get_secret_value().lower():
        raise ValueError("Password must not contain the username.")


class UserCreate(InputModel):
    username: Username
    password: NewPassword
    employee_id: Id | None = None  # one user per employee (unique in the database)
    role_ids: IdList = Field(default_factory=list)
    active: bool = True
    is_superuser: bool = False  # only a superuser may set this - enforced in the API
    must_change_password: bool = True

    @model_validator(mode="after")
    def _check(self):
        _password_must_not_contain_username(self.username, self.password)
        return self


class UserUpdate(UpdateModel):
    """Passwords are changed through schemas.auth (ChangePasswordRequest / AdminPasswordReset)."""

    non_nullable = frozenset(
        {"active", "is_superuser", "role_ids", "must_change_password"}
    )
    employee_id: Id | None = None  # null unlinks the employee
    role_ids: IdList | None = None
    active: bool | None = None
    is_superuser: bool | None = None
    must_change_password: bool | None = None


class UserBrief(OutputModel):
    id: int
    username: str


class UserOut(OutputModel):
    id: int
    username: str
    employee_id: int | None
    active: bool
    is_superuser: bool
    must_change_password: bool
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime
    roles: list[RoleBrief] = Field(default_factory=list)


User = UserOut
