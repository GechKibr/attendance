from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select

from app.core.clock import utcnow
from app.core.deps import (
    CurrentSession,
    CurrentUser,
    DbSession,
    get_client_ip,
    get_user_agent,
    require_superuser,
)
from app.core.security import (
    generate_token,
    hash_password,
    hash_token,
    password_needs_rehash,
    verify_password,
)
from app.models.auth_session import AuthSession
from app.models.user import User
from app.schemas.auth import (
    AdminPasswordReset,
    ChangePasswordRequest,
    LoginRequest,
    MeOut,
    SessionOut,
    TokenOut,
)
from app.schemas.common import Message
from app.schemas.user import UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def login(payload: LoginRequest, request: Request, db: DbSession):
    user = db.scalar(select(User).where(User.username == payload.username))
    if user is None or not verify_password(
        payload.password.get_secret_value(), user.password_hash
    ):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Invalid username or password"
        )
    if not user.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account is disabled")

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password.get_secret_value())
    token = generate_token()
    session = AuthSession(
        user_id=user.id,
        token_hash=hash_token(token),
        expires_at=utcnow() + timedelta(minutes=60),
        ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
        last_used_at=utcnow(),
    )
    user.last_login_at = utcnow()
    db.add(session)
    db.commit()
    db.refresh(session)
    return TokenOut(
        access_token=token,
        expires_at=session.expires_at,
        user=UserOut.model_validate(user),
    )


@router.get("/me", response_model=MeOut)
def me(user: CurrentUser):
    result = MeOut.model_validate(user)
    result.permissions = sorted(
        {
            f"{permission.resource}:{permission.action}"
            for role in user.roles
            for permission in role.permissions
        }
    )
    return result


@router.get("/sessions", response_model=list[SessionOut])
def sessions(current: CurrentSession, db: DbSession):
    rows = db.scalars(
        select(AuthSession)
        .where(AuthSession.user_id == current.user_id)
        .order_by(AuthSession.created_at.desc())
    ).all()
    return [
        SessionOut.model_validate(row).model_copy(
            update={"is_current": row.id == current.id}
        )
        for row in rows
    ]


@router.post("/logout", response_model=Message)
def logout(current: CurrentSession, db: DbSession):
    current.revoked_at = utcnow()
    db.commit()
    return Message(detail="Logged out.")


@router.delete("/sessions/{session_id}", response_model=Message)
def revoke_session(session_id: int, user: CurrentUser, db: DbSession):
    session = db.scalar(
        select(AuthSession).where(
            AuthSession.id == session_id, AuthSession.user_id == user.id
        )
    )
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")
    session.revoked_at = utcnow()
    db.commit()
    return Message(detail="Session revoked.")


@router.post("/password", response_model=Message)
def change_password(payload: ChangePasswordRequest, user: CurrentUser, db: DbSession):
    if not verify_password(
        payload.current_password.get_secret_value(), user.password_hash
    ):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Current password is incorrect"
        )
    user.password_hash = hash_password(payload.new_password.get_secret_value())
    user.must_change_password = False
    db.commit()
    return Message(detail="Password changed.")


@router.post("/users/{user_id}/password", response_model=Message)
def reset_password(
    user_id: int,
    payload: AdminPasswordReset,
    db: DbSession,
    _: User = Depends(require_superuser),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    user.password_hash = hash_password(payload.new_password.get_secret_value())
    user.must_change_password = payload.must_change_password
    if payload.revoke_sessions:
        for session in user.sessions:
            session.revoked_at = utcnow()
    db.commit()
    return Message(detail="Password reset.")
