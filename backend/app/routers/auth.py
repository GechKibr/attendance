
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import get_db
from app.core.security import (
    create_session,
    get_current_user,
    revoke_session,
    verify_password,
    oauth2_scheme,
)
from app.models.auth import LoginResponse, UserResponse
from app.schemas.user import User


router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=LoginResponse)
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> LoginResponse:

    user = (
        db.query(User)
        .filter(User.username == form.username)
        .first()
    )

    if (
        user is None
        or not user.active
        or not verify_password(form.password, user.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        token, expires_at = create_session(user, db)

        # Make sure user roles are available for serialization.
        db.refresh(user)

        response = LoginResponse(
            access_token=token,
            expires_at=expires_at,
            user=UserResponse.model_validate(user),
        )

        db.commit()
        return response

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create authentication session.",
        )


@router.post("/logout")
def logout(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> dict[str, str]:

    try:
        revoke_session(token, db)
        db.commit()

        return {"message": "Session is ended."}

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to end session.",
        )


@router.get("/me", response_model=UserResponse)
def me(
    user: User = Depends(get_current_user),
) -> User:
    return user
