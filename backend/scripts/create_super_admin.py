"""Create the initial super-admin account."""

import argparse
import sys
from pathlib import Path

# ``python scripts/create_super_admin.py`` places ``scripts/`` first on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import session_scope
from app.core.security import hash_password, validate_password_strength
from app.models.user import User

DEFAULT_USERNAME = "super_admin"
DEFAULT_PASSWORD = "password@1234"


def create_super_admin(
    db, username: str = DEFAULT_USERNAME, password: str = DEFAULT_PASSWORD
) -> bool:
    """Create a super-admin if the username does not already exist."""

    if db.query(User).filter(User.username == username).first() is not None:
        print(f"User already exists: {username}")
        return False

    validate_password_strength(password)
    db.add(
        User(
            username=username,
            password_hash=hash_password(password),
            active=True,
            is_superuser=True,
            must_change_password=True,
        )
    )
    db.flush()
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", default=DEFAULT_USERNAME)
    parser.add_argument("--password", default=DEFAULT_PASSWORD)
    args = parser.parse_args()

    print("Creating super-admin account...")
    with session_scope() as db:
        created = create_super_admin(db, args.username, args.password)

    if created:
        print(f"Created super-admin: {args.username}")
        print("The account is marked to change its password on first login.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
