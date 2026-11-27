from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.deps import DbSession, require_superuser
from app.core.security import hash_password
from app.models.permission import Permission
from app.models.role import Role
from app.models.user import User
from app.schemas.permission import PermissionCreate, PermissionOut
from app.schemas.role import RoleCreate, RoleOut, RoleUpdate
from app.schemas.user import UserCreate, UserOut, UserUpdate

router = APIRouter(prefix="/admin", tags=["access-control"])


@router.get("/users", response_model=list[UserOut])
def list_users(db: DbSession, _: User = Depends(require_superuser)):
    return db.scalars(
        select(User).options(selectinload(User.roles)).order_by(User.username)
    ).all()


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate, db: DbSession, _: User = Depends(require_superuser)
):
    data = payload.model_dump(exclude={"password", "role_ids"})
    user = User(
        **data, password_hash=hash_password(payload.password.get_secret_value())
    )
    if payload.role_ids:
        user.roles = list(
            db.scalars(select(Role).where(Role.id.in_(payload.role_ids))).all()
        )
    db.add(user)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Username or employee link already exists."
        ) from exc
    db.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: DbSession,
    _: User = Depends(require_superuser),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.")
    data = payload.model_dump(exclude_unset=True, exclude={"role_ids"})
    for field, value in data.items():
        setattr(user, field, value)
    if "role_ids" in payload.model_fields_set:
        user.roles = list(
            db.scalars(select(Role).where(Role.id.in_(payload.role_ids or []))).all()
        )
    db.commit()
    return user


@router.get("/roles", response_model=list[RoleOut])
def list_roles(db: DbSession, _: User = Depends(require_superuser)):
    return db.scalars(
        select(Role).options(selectinload(Role.permissions)).order_by(Role.name)
    ).all()


@router.post("/roles", response_model=RoleOut, status_code=status.HTTP_201_CREATED)
def create_role(
    payload: RoleCreate, db: DbSession, _: User = Depends(require_superuser)
):
    role = Role(name=payload.name, description=payload.description)
    role.permissions = list(
        db.scalars(
            select(Permission).where(Permission.id.in_(payload.permission_ids))
        ).all()
    )
    db.add(role)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Role name already exists."
        ) from exc
    db.refresh(role)
    return role


@router.patch("/roles/{role_id}", response_model=RoleOut)
def update_role(
    role_id: int,
    payload: RoleUpdate,
    db: DbSession,
    _: User = Depends(require_superuser),
):
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found.")
    if role.is_system and payload.name is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "System roles cannot be renamed.")
    for field, value in payload.model_dump(
        exclude_unset=True, exclude={"permission_ids"}
    ).items():
        setattr(role, field, value)
    if "permission_ids" in payload.model_fields_set:
        role.permissions = list(
            db.scalars(
                select(Permission).where(
                    Permission.id.in_(payload.permission_ids or [])
                )
            ).all()
        )
    db.commit()
    return role


@router.get("/permissions", response_model=list[PermissionOut])
def list_permissions(db: DbSession, _: User = Depends(require_superuser)):
    return db.scalars(
        select(Permission).order_by(Permission.resource, Permission.action)
    ).all()


# @router.post(
#     "/permissions", response_model=PermissionOut, status_code=status.HTTP_201_CREATED
# )
# def create_permission(
#     payload: PermissionCreate, db: DbSession, _: User = Depends(require_superuser)
# ):
#     permission = Permission(**payload.model_dump())
#     db.add(permission)
#     try:
#         db.commit()
#     except Exception as exc:
#         db.rollback()
#         raise HTTPException(
#             status.HTTP_409_CONFLICT, "Permission already exists."
#         ) from exc
#     db.refresh(permission)
#     return permission
