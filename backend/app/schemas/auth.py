from datetime import datetime

from pydantic import Field, model_validator

from app.schemas.common import InputModel, LoginPassword, NewPassword, OutputModel, text
from app.schemas.user import UserOut

__all__ = [
    "AdminPasswordReset",
    "ChangePasswordRequest",
    "LoginRequest",
    "MeOut",
    "SessionOut",
    "TokenOut",
]


class LoginRequest(InputModel):
    """Only the format is checked here: the password strength rule applies when a password is SET."""

    username: text(1, 100)
    password: LoginPassword


class TokenOut(OutputModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserOut


class MeOut(UserOut):
    """The logged-in user with the permission codes the frontend uses to show/hide screens."""

    permissions: list[str] = Field(default_factory=list)


class SessionOut(OutputModel):
    id: int
    created_at: datetime
    expires_at: datetime
    last_used_at: datetime | None
    ip_address: str | None
    user_agent: str | None
    is_current: bool = False  # set by the API


class ChangePasswordRequest(InputModel):
    current_password: LoginPassword
    new_password: NewPassword

    @model_validator(mode="after")
    def _differs(self):
        if (
            self.current_password.get_secret_value()
            == self.new_password.get_secret_value()
        ):
            raise ValueError("The new password must be different from the current one.")
        return self


class AdminPasswordReset(InputModel):
    new_password: NewPassword
    must_change_password: bool = True
    revoke_sessions: bool = True
