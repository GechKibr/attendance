from app.core.security import verify_password
from app.models.role import Role
from app.models.user import User
from scripts.create_super_admin import DEFAULT_PASSWORD, create_super_admin
from scripts.seed_roles import seed_roles


def test_seed_roles_is_idempotent(db):
    created_roles, created_permissions = seed_roles(db)
    assert created_roles == 4
    assert created_permissions > 0
    assert db.query(Role).count() == 4
    assert db.query(Role).filter_by(name="admin").one().permissions

    created_roles, created_permissions = seed_roles(db)
    assert (created_roles, created_permissions) == (0, 0)
    assert db.query(Role).count() == 4


def test_create_super_admin_uses_defaults_and_does_not_overwrite(db):
    assert create_super_admin(db)
    user = db.query(User).filter_by(username="super_admin").one()
    assert user.is_superuser
    assert user.must_change_password
    assert verify_password(DEFAULT_PASSWORD, user.password_hash)

    assert not create_super_admin(db, password="another-password@123")
    assert verify_password(DEFAULT_PASSWORD, user.password_hash)
