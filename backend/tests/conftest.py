"""Shared test setup: SQLite instead of PostgreSQL (PG-only constructs are neutralized below)."""

import os

os.environ.update(
    DATABASE_URL="sqlite://",
    SECRET_KEY="test-secret-key-test-secret-key-0123456789",
    ENVIRONMENT="testing",
    MAX_FAILED_LOGINS="3",
    SESSION_TOUCH_SECONDS="0",
    TIMEZONE="Africa/Addis_Ababa",  # UTC+3 - exercises the local-time logic
)

import pytest
from sqlalchemy import JSON, CheckConstraint, create_engine
from sqlalchemy.dialects.postgresql import JSONB, ExcludeConstraint
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool


@compiles(JSONB, "sqlite")
def _jsonb_sqlite(t, c, **kw):
    return "JSON"


import app.models  # noqa: E402,F401  (registers every table)
from app.core.database import Base  # noqa: E402
from app.models import Shift  # noqa: E402
from app.services import recognition_service, settings_service  # noqa: E402
from app.services.face_matcher import matcher  # noqa: E402

# PostgreSQL-only pieces that SQLite cannot create (they are covered by the real database):
Shift.__table__.c.working_days.type = JSON()
for _t in Base.metadata.tables.values():
    for _c in list(_t.constraints):
        if isinstance(_c, ExcludeConstraint) or (
            isinstance(_c, CheckConstraint) and "cardinality" in str(_c.sqltext)
        ):
            _t.constraints.discard(_c)


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        settings_service.clear_cache()
        matcher.load(session)  # empty matrix
        recognition_service.set_liveness_checker(None)
        yield session
