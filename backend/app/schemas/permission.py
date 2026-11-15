from pydantic import computed_field

from app.schemas.common import InputModel, OutputModel, optional_text, text

__all__ = ["PermissionCreate", "PermissionOut"]

_ID = r"^[a-z][a-z0-9_]*$"


class PermissionCreate(InputModel):
    """A permission is identified by resource + action (unique together), e.g. attendance:read."""

    resource: text(2, 100, _ID)
    action: text(2, 50, _ID)
    description: optional_text(255)


class PermissionOut(OutputModel):
    id: int
    resource: str
    action: str
    description: str | None

    @computed_field
    @property
    def code(self) -> str:
        return f"{self.resource}:{self.action}"


Permission = PermissionOut
