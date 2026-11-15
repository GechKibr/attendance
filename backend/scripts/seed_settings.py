"""Seed missing runtime settings from the application defaults."""

import sys
from collections.abc import Sequence
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

# ``python scripts/seed_settings.py`` places ``scripts/`` first on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import session_scope
from app.models.seed_data import DEFAULT_SETTINGS
from app.models.system_setting import SystemSetting

SettingSeed = tuple[str, object, str]


def get_settings_data() -> Sequence[SettingSeed]:
    """Return the default settings as key/value/description tuples."""

    return [
        (key, value, description)
        for key, (value, description) in DEFAULT_SETTINGS.items()
    ]


def seed_settings(db: Session) -> tuple[int, int]:
    """Insert missing settings without changing persisted values."""

    existing = set(db.scalars(select(SystemSetting.key)))
    created = 0

    for key, value, description in get_settings_data():
        if key in existing:
            print(f"Already exists: {key}")
            continue

        db.add(
            SystemSetting(
                key=key,
                value=value,
                description=description,
            )
        )
        existing.add(key)
        created += 1
        print(f"Created: {key}")

    db.flush()
    return created, len(existing) - created


def main() -> int:
    """Run settings seeding inside one commit/rollback transaction."""

    print("Starting settings seeding...")
    try:
        with session_scope() as db:
            created, existing = seed_settings(db)
    except SQLAlchemyError as exc:
        print(f"Settings seeding failed; all changes were rolled back: {exc}")
        return 1

    print("\nSettings seeding completed.")
    print(f"Created: {created}")
    print(f"Already existed: {existing}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
