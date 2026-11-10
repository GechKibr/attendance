from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permission
from app.models import (
    PermissionCreate,
    PermissionResponse,
    PermissionUpdate,
    RoleCreate,
    RoleDetailResponse,
    RoleUpdate,
    UserResponse,
)
from app.schemas import Permission, Role, User


router = APIRouter(
    prefix="/admin/access-control",
    tags=["access control"],
    dependencies=[Depends(require_permission("roles", "manage"))],
)


def permission_or_404(permission_id: int, db: Session) -> Permission:
    permission = db.get(Permission, permission_id)
    if permission is None:
        raise HTTPException(status_code=404, detail="Permission not found.")
    return permission


def role_or_404(role_id: int, db: Session) -> Role:
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=404, detail="Role not found.")
    return role


def permissions_for_ids(permission_ids: list[int], db: Session) -> list[Permission]:
    unique_ids = list(dict.fromkeys(permission_ids))
    permissions = (
        db.query(Permission).filter(Permission.id.in_(unique_ids)).all()
        if unique_ids
        else []
    )
    if len(permissions) != len(unique_ids):
        raise HTTPException(
            status_code=422,
            detail="One or more permission IDs do not exist.",
        )
    return permissions


@router.get("/permissions", response_model=list[PermissionResponse])
def list_permissions(db: Session = Depends(get_db)) -> list[Permission]:
    return db.query(Permission).order_by(Permission.resource, Permission.action).all()


@router.post(
    "/permissions",
    response_model=PermissionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_permission(
    payload: PermissionCreate,
    db: Session = Depends(get_db),
) -> Permission:
    permission = Permission(
        name=f"{payload.resource}:{payload.action}",
        resource=payload.resource,
        action=payload.action,
        description=payload.description,
    )
    db.add(permission)
    try:
        db.commit()
        db.refresh(permission)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A permission with this resource and action already exists.",
        ) from exc
    return permission


@router.put("/permissions/{permission_id}", response_model=PermissionResponse)
def update_permission(
    permission_id: int,
    payload: PermissionUpdate,
    db: Session = Depends(get_db),
) -> Permission:
    permission = permission_or_404(permission_id, db)
    if payload.resource is not None:
        permission.resource = payload.resource
    if payload.action is not None:
        permission.action = payload.action
    if payload.resource is not None or payload.action is not None:
        permission.name = f"{permission.resource}:{permission.action}"
    if payload.description is not None:
        permission.description = payload.description
    try:
        db.commit()
        db.refresh(permission)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A permission with this resource and action already exists.",
        ) from exc
    return permission


@router.delete("/permissions/{permission_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_permission(permission_id: int, db: Session = Depends(get_db)) -> None:
    permission = permission_or_404(permission_id, db)
    if permission.roles:
        raise HTTPException(
            status_code=409,
            detail="Remove this permission from all roles before deleting it.",
        )
    db.delete(permission)
    db.commit()


@router.get("/roles", response_model=list[RoleDetailResponse])
def list_roles(db: Session = Depends(get_db)) -> list[Role]:
    return db.query(Role).order_by(Role.name).all()


@router.post(
    "/roles",
    response_model=RoleDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_role(payload: RoleCreate, db: Session = Depends(get_db)) -> Role:
    role = Role(
        name=payload.name,
        description=payload.description,
        permissions=permissions_for_ids(payload.permission_ids, db),
    )
    db.add(role)
    try:
        db.commit()
        db.refresh(role)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A role with this name already exists.",
        ) from exc
    return role


@router.put("/roles/{role_id}", response_model=RoleDetailResponse)
def update_role(
    role_id: int,
    payload: RoleUpdate,
    db: Session = Depends(get_db),
) -> Role:
    role = role_or_404(role_id, db)
    if payload.name is not None:
        role.name = payload.name
    if payload.description is not None:
        role.description = payload.description
    if payload.permission_ids is not None:
        role.permissions = permissions_for_ids(payload.permission_ids, db)
    try:
        db.commit()
        db.refresh(role)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A role with this name already exists.",
        ) from exc
    return role


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_role(role_id: int, db: Session = Depends(get_db)) -> None:
    role = role_or_404(role_id, db)
    if role.name == "admin":
        raise HTTPException(status_code=409, detail="The admin role cannot be deleted.")
    if role.users:
        raise HTTPException(
            status_code=409,
            detail="Remove this role from all users before deleting it.",
        )
    db.delete(role)
    db.commit()


@router.get("/users", response_model=list[UserResponse])
def list_users(db: Session = Depends(get_db)) -> list[User]:
    return db.query(User).order_by(User.username).all()


@router.put("/users/{user_id}/roles", response_model=UserResponse)
def update_user_roles(
    user_id: int,
    role_ids: list[int],
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    unique_ids = list(dict.fromkeys(role_ids))
    user.roles = (
        db.query(Role).filter(Role.id.in_(unique_ids)).all()
        if unique_ids
        else []
    )
    if len(user.roles) != len(unique_ids):
        raise HTTPException(status_code=422, detail="One or more role IDs do not exist.")
    if user.is_superuser and not any(role.name == "admin" for role in user.roles):
        raise HTTPException(
            status_code=422,
            detail="A superuser must keep the admin role.",
        )
    db.commit()
    db.refresh(user)
    return user
