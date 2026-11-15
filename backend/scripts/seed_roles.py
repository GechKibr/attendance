"""Seed the default roles, permissions, and role-permission assignments."""

import sys
from collections.abc import Sequence
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

# ``python scripts/seed_roles.py`` places ``scripts/`` first on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import session_scope
from app.models.permission import Permission
from app.models.role import Role
from app.models.seed_data import DEFAULT_PERMISSIONS, DEFAULT_ROLES

PermissionSeed = tuple[str, str, str]


def get_permissions_data() -> Sequence[PermissionSeed]:
    """Return the permissions referenced by the default roles."""

    return [
        (
            resource,
            action,
            (
                f"{action.replace('_', ' ').capitalize()} "
                f"{resource.replace('_', ' ')}"
            ),
        )
        for resource, action in DEFAULT_PERMISSIONS
    ]


def _permission_matches(permission: Permission, pattern: str) -> bool:
    resource, action = pattern.split(":", 1)
    return (
        permission.resource == resource
        and (action == "*" or permission.action == action)
    )


def seed_roles(db: Session) -> tuple[int, int]:
    """Insert missing permissions/roles and add missing role assignments."""

    permissions_by_code = {
        permission.code: permission
        for permission in db.scalars(select(Permission))
    }
    created_permissions = 0
    for resource, action, description in get_permissions_data():
        code = f"{resource}:{action}"
        if code in permissions_by_code:
            continue
        permission = Permission(
            resource=resource,
            action=action,
            description=description,
        )
        db.add(permission)
        permissions_by_code[code] = permission
        created_permissions += 1

    db.flush()
    all_permissions = list(permissions_by_code.values())
    roles_by_name = {role.name: role for role in db.scalars(select(Role))}
    created_roles = 0

    for name, patterns in DEFAULT_ROLES.items():
        role = roles_by_name.get(name)
        if role is None:
            role = Role(
                name=name,
                description=f"Default {name} role",
                is_system=True,
            )
            db.add(role)
            roles_by_name[name] = role
            created_roles += 1
        else:
            role.is_system = True

        wanted = (
            all_permissions
            if patterns == "*"
            else [
                permission
                for permission in all_permissions
                if any(_permission_matches(permission, pattern) for pattern in patterns)
            ]
        )
        assigned = {permission.code for permission in role.permissions}
        role.permissions.extend(
            permission for permission in wanted if permission.code not in assigned
        )

    db.flush()
    return created_roles, created_permissions


def main() -> int:
    """Run role seeding inside one commit/rollback transaction."""

    print("Starting default role seeding...")
    try:
        with session_scope() as db:
            created_roles, created_permissions = seed_roles(db)
    except SQLAlchemyError as exc:
        print(f"Role seeding failed; all changes were rolled back: {exc}")
        return 1

    print("\nDefault role seeding completed.")
    print(f"Roles created: {created_roles}")
    print(f"Permissions created: {created_permissions}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
