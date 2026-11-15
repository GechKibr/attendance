"""FastAPI dependencies: DB session, current user/session, permissions, kiosk device auth.

Usage in a router:
    @router.get("/employees")
    def list_employees(db: DbSession, user: User = Depends(require_permission("employee", "read"))): ...
    @router.get("/me")
    def me(user: CurrentUser): ...
    @router.post("/kiosk/scan")
    def scan(device: CurrentDevice, db: DbSession): ...
"""

from collections.abc import Iterator
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.clock import as_utc, utcnow
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_token
from app.models import AuthSession, Device, Role, User

DEVICE_KEY_HEADER = "X-Device-Key"

_bearer = HTTPBearer(auto_error=False)
_device_key = APIKeyHeader(name=DEVICE_KEY_HEADER, auto_error=False)


def _unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


# ------------------------------------------------------------------ database
def get_db() -> Iterator[Session]:
    """One session per request. Endpoints/services call db.commit(); errors roll back."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]


# ------------------------------------------------------------------ request info
def get_client_ip(request: Request) -> str | None:
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()[:45]
    return request.client.host if request.client else None


def get_user_agent(request: Request) -> str | None:
    ua = request.headers.get("user-agent")
    return ua[:255] if ua else None


# ------------------------------------------------------------------ user authentication
def get_current_session(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> AuthSession:
    if credentials is None or not credentials.credentials:
        raise _unauthorized()

    stmt = (
        select(AuthSession)
        .options(
            joinedload(AuthSession.user)
            .selectinload(User.roles)
            .selectinload(Role.permissions)
        )
        .where(AuthSession.token_hash == hash_token(credentials.credentials))
    )
    session = db.scalars(stmt).unique().first()
    if session is None or not session.is_valid:
        raise _unauthorized("Invalid or expired session")
    if not session.user.active:
        raise _unauthorized("Account is disabled")

    # write last_used_at at most once per `session_touch_seconds` (avoid a write on every request)
    now = utcnow()
    if session.last_used_at is None or (
        now - as_utc(session.last_used_at)
        > timedelta(seconds=settings.session_touch_seconds)
    ):
        session.last_used_at = now
        db.commit()
    return session


CurrentSession = Annotated[AuthSession, Depends(get_current_session)]


def get_current_user(session: CurrentSession) -> User:
    return session.user


CurrentUser = Annotated[User, Depends(get_current_user)]


# ------------------------------------------------------------------ authorization
def require_permission(resource: str, action: str):
    """Dependency factory: 403 unless the user (or a superuser) has resource:action."""

    def checker(user: CurrentUser) -> User:
        if not user.has_permission(resource, action):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, f"Missing permission: {resource}:{action}"
            )
        return user

    return checker


def require_any_permission(*pairs: tuple[str, str]):
    """Allow if the user has at least one of the (resource, action) pairs."""

    def checker(user: CurrentUser) -> User:
        if not any(user.has_permission(r, a) for r, a in pairs):
            needed = ", ".join(f"{r}:{a}" for r, a in pairs)
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Requires one of: {needed}")
        return user

    return checker


def require_roles(*role_names: str):
    """Allow if the user has at least one of the named roles (superusers always pass)."""

    def checker(user: CurrentUser) -> User:
        if not (user.is_superuser or any(user.has_role(n) for n in role_names)):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, f"Requires role: {' or '.join(role_names)}"
            )
        return user

    return checker


def require_superuser(user: CurrentUser) -> User:
    if not user.is_superuser:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Superuser only")
    return user


# ------------------------------------------------------------------ kiosk device authentication
def get_current_device(
    db: DbSession,
    api_key: Annotated[str | None, Depends(_device_key)],
) -> Device:
    if not api_key:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing device key")
    device = db.scalars(
        select(Device).where(Device.api_key_hash == hash_token(api_key))
    ).first()
    if device is None or not device.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or inactive device")

    now = utcnow()
    if device.last_seen_at is None or (
        now - as_utc(device.last_seen_at)
        > timedelta(seconds=settings.session_touch_seconds)
    ):
        device.last_seen_at = now
        db.commit()
    return device


CurrentDevice = Annotated[Device, Depends(get_current_device)]
