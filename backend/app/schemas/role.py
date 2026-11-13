from app.schemas.common import IdList, InputModel, OutputModel, UpdateModel, optional_text, text
from app.schemas.permission import PermissionOut

__all__ = ["RoleBrief", "RoleCreate", "RoleUpdate", "RoleOut"]

RoleName = text(2, 50, r"^[a-z][a-z0-9_]*$")


class RoleBrief(OutputModel):
    id: int
    name: str


class RoleCreate(InputModel):
    name: RoleName
    description: optional_text(255) = None
    permission_ids: IdList = []


class RoleUpdate(UpdateModel):
    """System roles (is_system) cannot be renamed or deleted - enforced by the service."""
    non_nullable = frozenset({"name", "permission_ids"})
    name: RoleName | None = None
    description: optional_text(255) = None
    permission_ids: IdList | None = None


class RoleOut(OutputModel):
    id: int
    name: str
    description: str | None
    is_system: bool
    permissions: list[PermissionOut] = []


Role = RoleOut
