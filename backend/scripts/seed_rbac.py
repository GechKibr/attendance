from app.core.database import SessionLocal

from app.schemas import Role, Permission


ROLES = {
    "employee": "Regular employee account",
    "admin": "System administrator",
    "hr_admin": "Human resources administrator",
}


PERMISSIONS = [
    ("employees", "create", "Create employees"),
    ("employees", "read", "View employees"),
    ("employees", "update", "Update employees"),
    ("employees", "delete", "Deactivate employees"),

    ("attendance", "create", "Create attendance"),
    ("attendance", "read", "View attendance"),
    ("attendance", "update", "Update attendance"),

    ("departments", "manage", "Manage departments"),
    ("positions", "manage", "Manage positions"),
    ("shifts", "manage", "Manage shifts"),
    ("holidays", "manage", "Manage holidays"),
    ("corrections", "create", "Request attendance corrections"),
    ("corrections", "read", "View attendance corrections"),
    ("corrections", "update", "Review attendance corrections"),

    ("users", "manage", "Manage user accounts"),

    ("reports", "read", "View reports"),

    ("roles", "manage", "Manage roles and permissions"),
]


def seed_rbac():

    with SessionLocal.begin() as db:

        # Create roles
        roles = {}

        for name, description in ROLES.items():

            role = db.query(Role).filter_by(name=name).first()

            if role is None:
                role = Role(
                    name=name,
                    description=description,
                )
                db.add(role)

            roles[name] = role

        # Create permissions
        permissions = {}

        for resource, action, description in PERMISSIONS:

            key = (resource, action)

            permission = (
                db.query(Permission)
                .filter_by(
                    resource=resource,
                    action=action,
                )
                .first()
            )

            if permission is None:
                permission = Permission(
                    name=f"{resource}:{action}",
                    resource=resource,
                    action=action,
                    description=description,
                )
                db.add(permission)

            permissions[key] = permission

        db.flush()

        # Assign all permissions to admin
        roles["admin"].permissions = list(permissions.values())

        # HR permissions
        hr_permissions = [
            ("employees", "create"),
            ("employees", "read"),
            ("employees", "update"),
            ("departments", "manage"),
            ("positions", "manage"),
            ("shifts", "manage"),
            ("holidays", "manage"),
            ("corrections", "create"),
            ("corrections", "read"),
            ("corrections", "update"),
            ("attendance", "read"),
            ("attendance", "update"),
            ("reports", "read"),
        ]

        roles["hr_admin"].permissions = [
            permissions[key]
            for key in hr_permissions
        ]

        # Employee permissions
        employee_permissions = [
            ("attendance", "read"),
            ("attendance", "create"),
            ("corrections", "create"),
        ]

        roles["employee"].permissions = [
            permissions[key]
            for key in employee_permissions
        ]

    print("RBAC roles and permissions seeded successfully.")


if __name__ == "__main__":
    seed_rbac()