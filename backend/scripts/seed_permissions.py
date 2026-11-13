"""Seed the initial permission catalogue without changing any relationships.

The current Permission ORM model identifies a permission by the unique
``(resource, action)`` pair; it does not have a separate ``name`` column.
The catalogue below follows the requested resource/action names. Existing
router guards currently use some legacy singular resource names (for example
``employee:read``), so adding this catalogue does not by itself change access
to existing endpoints.
"""

from collections.abc import Sequence
from pathlib import Path
import sys

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

# ``python scripts/seed_permissions.py`` places ``scripts/`` first on
# sys.path, so explicitly add the backend project root for ``app`` imports.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import session_scope
from app.models.permission import Permission

PermissionSeed = tuple[str, str, str]


def get_permissions_data() -> Sequence[PermissionSeed]:
    """Return the initial permission catalogue as resource/action/description tuples."""

    catalogue = {
        "users": ("create", "read", "update", "delete", "manage"),
        "roles": ("create", "read", "update", "delete", "manage"),
        "permissions": ("read", "manage"),
        "employees": ("create", "read", "update", "delete", "manage"),
        "departments": ("create", "read", "update", "delete", "manage"),
        "positions": ("create", "read", "update", "delete", "manage"),
        "attendance": ("create", "read", "update", "delete", "manage", "correct"),
        "shifts": ("create", "read", "update", "delete", "manage"),
        "holidays": ("create", "read", "update", "delete", "manage"),
        "leave": ("create", "read", "update", "delete", "approve", "manage"),
        "corrections": ("create", "read", "approve", "reject", "manage"),
        "reports": ("read", "export", "manage"),
        "devices": ("create", "read", "update", "delete", "manage"),
        "notifications": ("create", "read", "update", "delete", "manage"),
        "audit_logs": ("read", "manage"),
        "settings": ("read", "update", "manage"),
    }

    return [
        (
            resource,
            action,
            f"{action.replace('_', ' ').capitalize()} {resource.replace('_', ' ')}",
        )
        for resource, actions in catalogue.items()
        for action in actions
    ]


def seed_permissions(db: Session) -> tuple[int, int]:
    """Insert missing permissions in the supplied transaction.

    Existing rows are identified by the Permission model's unique
    ``(resource, action)`` constraint. No existing row or relationship is
    updated. The caller owns the transaction; this function flushes pending
    inserts so constraint errors are raised before the transaction commits.
    """

    permissions = list(get_permissions_data())
    existing = {
        (resource, action)
        for resource, action in db.execute(
            select(Permission.resource, Permission.action)
        ).all()
    }
    created = 0

    for resource, action, description in permissions:
        key = (resource, action)
        if key in existing:
            print(f"Already exists: {resource}:{action}")
            continue

        db.add(
            Permission(
                resource=resource,
                action=action,
                description=description,
            )
        )
        existing.add(key)
        created += 1
        print(f"Created: {resource}:{action}")

    db.flush()
    return created, len(permissions) - created


def main() -> int:
    """Run the permission seed inside one commit/rollback transaction."""

    print("Starting permission seeding...")
    try:
        with session_scope() as db:
            created, existing = seed_permissions(db)
    except SQLAlchemyError as exc:
        print(f"Permission seeding failed; all changes were rolled back: {exc}")
        return 1

    print("\nPermission seeding completed.")
    print(f"Created: {created}")
    print(f"Already existed: {existing}")
    print(
        "\nNote: the current routers use some legacy singular permission "
        "resources; this script only seeds catalogue rows and does not alter "
        "role-permission or user-role relationships."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
