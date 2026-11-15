"""Tests for app/core + services/auth_service using SQLite and a tiny FastAPI app."""

import os

os.environ.update(
    DATABASE_URL="sqlite://",
    SECRET_KEY="test-secret-key-test-secret-key-0123456789",
    ENVIRONMENT="testing",
    MAX_FAILED_LOGINS="3",
    SESSION_TOUCH_SECONDS="0",
)

from datetime import timedelta

import pytest
from fastapi import Depends, FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool


@compiles(JSONB, "sqlite")
def _jsonb_sqlite(t, c, **kw):
    return "JSON"


from app.core import deps, security
from app.core.clock import utcnow
from app.core.config import Settings
from app.core.database import Base
from app.models import AuthSession, Department, Device, Employee, Permission, Role, User  # noqa
from app.services import auth_service as auth

TABLES = [
    "departments",
    "positions",
    "employees",
    "users",
    "roles",
    "permissions",
    "user_roles",
    "role_permissions",
    "auth_sessions",
    "devices",
]
PW = "Correct-Horse-9"


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine, tables=[Base.metadata.tables[t] for t in TABLES])
    with Session(engine, expire_on_commit=False) as s:
        yield s


@pytest.fixture()
def client(db):
    app = FastAPI()

    @app.post("/login")
    def login(username: str, password: str):
        try:
            user = auth.authenticate_user(db, username, password)
        except auth.InvalidCredentials:
            raise HTTPException(401, "Invalid username or password")
        except auth.AccountLocked:
            raise HTTPException(423, "Account locked")
        token, _ = auth.create_session(db, user)
        return {"token": token}

    @app.get("/me")
    def me(user: deps.CurrentUser):
        return {"username": user.username}

    @app.post("/logout")
    def logout(session: deps.CurrentSession):
        auth.revoke_session(db, session)

    @app.get("/employees")
    def employees(user=Depends(deps.require_permission("employee", "read"))):
        return "ok"

    @app.get("/hr-only")
    def hr_only(user=Depends(deps.require_roles("hr"))):
        return "ok"

    @app.get("/kiosk")
    def kiosk(device: deps.CurrentDevice):
        return {"device": device.name}

    app.dependency_overrides[deps.get_db] = lambda: db
    return TestClient(app)


def make_user(db, username="alice", superuser=False, active=True, perms=(), role="hr"):
    u = User(
        username=username,
        password_hash=security.hash_password(PW),
        is_superuser=superuser,
        active=active,
    )
    if perms:
        r = Role(name=role)
        r.permissions = [Permission(resource=a, action=b) for a, b in perms]
        u.roles = [r]
    db.add(u)
    db.commit()
    return u


def login(client, username="alice", password=PW):
    return client.post("/login", params={"username": username, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------- security helpers
def test_password_hashing():
    h = security.hash_password(PW)
    assert h != PW and security.verify_password(PW, h)
    assert not security.verify_password("wrong", h)
    assert not security.verify_password(PW, "not-a-hash")
    assert not security.password_needs_rehash(h)


def test_password_and_pin_validation():
    for bad in ("short1", "alllettersandnodigits", "1234567890", "aaaaaaaaaa1"):
        with pytest.raises(ValueError):
            security.validate_password_strength(bad)
    security.validate_password_strength(PW)
    h = security.hash_pin("4821")
    assert security.verify_pin("4821", h) and not security.verify_pin("0000", h)
    assert not security.verify_pin("4821", None)
    for bad in ("12", "abcd", "123456789"):
        with pytest.raises(ValueError):
            security.hash_pin(bad)


def test_token_hashing():
    t = security.generate_token()
    h = security.hash_token(t)
    assert len(h) == 64 and h != t and h == security.hash_token(t)
    assert security.tokens_match(t, h) and not security.tokens_match(t + "x", h)
    assert security.generate_device_api_key().startswith("dk_")


# ---------------------------------------------------------------- config
def test_settings_parsing(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "http://a.com, http://b.com")
    assert Settings(_env_file=None).cors_origins == ["http://a.com", "http://b.com"]
    monkeypatch.setenv("CORS_ORIGINS", '["http://c.com"]')
    assert Settings(_env_file=None).cors_origins == ["http://c.com"]


def test_settings_validation(monkeypatch):
    monkeypatch.setenv("TIMEZONE", "Not/AZone")
    with pytest.raises(Exception):
        Settings(_env_file=None)
    monkeypatch.setenv("TIMEZONE", "Africa/Addis_Ababa")
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SECRET_KEY", "replace-with-a-long-random-string-0123456789")
    with pytest.raises(Exception):
        Settings(_env_file=None)
    monkeypatch.setenv("SECRET_KEY", "x9Qm2-real-random-value-abcdefghijklmnop")
    assert Settings(_env_file=None).is_production


# ---------------------------------------------------------------- login / session
def test_login_and_me(client, db):
    make_user(db)
    r = login(client)
    assert r.status_code == 200
    token = r.json()["token"]
    assert client.get("/me", headers=bearer(token)).json() == {"username": "alice"}
    stored = db.query(AuthSession).one()
    assert (
        stored.token_hash == security.hash_token(token)
        and token not in stored.token_hash
    )
    assert stored.last_used_at is not None


def test_missing_and_bad_token(client, db):
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers=bearer("garbage")).status_code == 401


def test_wrong_password_and_unknown_user_same_response(client, db):
    make_user(db)
    a, b = login(client, password="nope-nope-1"), login(client, username="ghost")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_lockout_after_failures(client, db):
    make_user(db)
    for _ in range(3):
        assert login(client, password="wrong-wrong-1").status_code == 401
    assert login(client).status_code == 423  # right password, but locked
    u = db.query(User).one()
    u.locked_until = utcnow() - timedelta(seconds=1)  # lock expires
    db.commit()
    assert login(client).status_code == 200
    assert db.query(User).one().failed_login_count == 0


def test_logout_revokes(client, db):
    make_user(db)
    token = login(client).json()["token"]
    assert client.post("/logout", headers=bearer(token)).status_code == 200
    assert client.get("/me", headers=bearer(token)).status_code == 401


def test_expired_session(client, db):
    make_user(db)
    token = login(client).json()["token"]
    s = db.query(AuthSession).one()
    s.expires_at = utcnow() - timedelta(minutes=1)
    db.commit()
    assert client.get("/me", headers=bearer(token)).status_code == 401


def test_disabled_user_rejected_even_with_valid_token(client, db):
    u = make_user(db)
    token = login(client).json()["token"]
    u.active = False
    db.commit()
    assert client.get("/me", headers=bearer(token)).status_code == 401
    assert login(client).status_code == 401


def test_revoke_all_sessions(client, db):
    u = make_user(db)
    t1, t2 = login(client).json()["token"], login(client).json()["token"]
    assert auth.revoke_all_sessions(db, u.id) == 2
    assert client.get("/me", headers=bearer(t1)).status_code == 401
    assert client.get("/me", headers=bearer(t2)).status_code == 401


# ---------------------------------------------------------------- permissions
def test_permission_checks(client, db):
    make_user(db, "plain")
    make_user(db, "hrman", perms=[("employee", "read")], role="hr")
    make_user(db, "root", superuser=True)
    plain = login(client, "plain").json()["token"]
    hr = login(client, "hrman").json()["token"]
    root = login(client, "root").json()["token"]
    assert client.get("/employees", headers=bearer(plain)).status_code == 403
    assert client.get("/employees", headers=bearer(hr)).status_code == 200
    assert client.get("/employees", headers=bearer(root)).status_code == 200
    assert client.get("/hr-only", headers=bearer(plain)).status_code == 403
    assert client.get("/hr-only", headers=bearer(hr)).status_code == 200
    assert client.get("/hr-only", headers=bearer(root)).status_code == 200


# ---------------------------------------------------------------- device auth
def test_device_key_auth(client, db):
    key = security.generate_device_api_key()
    dev = Device(name="Front door", api_key_hash=security.hash_token(key))
    db.add(dev)
    db.commit()
    assert client.get("/kiosk").status_code == 401
    assert (
        client.get("/kiosk", headers={deps.DEVICE_KEY_HEADER: "dk_wrong"}).status_code
        == 401
    )
    r = client.get("/kiosk", headers={deps.DEVICE_KEY_HEADER: key})
    assert r.status_code == 200 and r.json() == {"device": "Front door"}
    assert db.get(Device, dev.id).last_seen_at is not None
    dev.active = False
    db.commit()
    assert (
        client.get("/kiosk", headers={deps.DEVICE_KEY_HEADER: key}).status_code == 401
    )
