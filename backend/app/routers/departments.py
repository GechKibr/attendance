from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permission
from app.models.department import (
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
)
from app.schemas.department import Department
from app.schemas.employee import Employee
from app.schemas.user import User


router = APIRouter(tags=["Departments"])


def department_or_404(department_id: int, db: Session) -> Department:
    department = db.get(Department, department_id)
    if department is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found.",
        )
    return department


@router.get("/departments", response_model=list[DepartmentResponse])
def list_departments(
    _: User = Depends(require_permission("departments", "manage")),
    db: Session = Depends(get_db),
) -> list[Department]:
    return db.query(Department).order_by(Department.name).all()


@router.get("/departments/{department_id}", response_model=DepartmentResponse)
def get_department(
    department_id: int,
    _: User = Depends(require_permission("departments", "manage")),
    db: Session = Depends(get_db),
) -> Department:
    return department_or_404(department_id, db)


@router.post(
    "/departments",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_department(
    payload: DepartmentCreate,
    _: User = Depends(require_permission("departments", "manage")),
    db: Session = Depends(get_db),
) -> Department:
    department = Department(**payload.model_dump())
    db.add(department)
    try:
        db.commit()
        db.refresh(department)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A department with this name already exists.",
        ) from exc
    return department


@router.put("/departments/{department_id}", response_model=DepartmentResponse)
def update_department(
    department_id: int,
    payload: DepartmentUpdate,
    _: User = Depends(require_permission("departments", "manage")),
    db: Session = Depends(get_db),
) -> Department:
    department = department_or_404(department_id, db)
    update_data = payload.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields were provided for update.",
        )

    for field, value in update_data.items():
        setattr(department, field, value)

    try:
        db.commit()
        db.refresh(department)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A department with this name already exists.",
        ) from exc
    return department


@router.delete(
    "/departments/{department_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_department(
    department_id: int,
    _: User = Depends(require_permission("departments", "manage")),
    db: Session = Depends(get_db),
) -> None:
    department = department_or_404(department_id, db)
    if db.query(Employee).filter(Employee.department_id == department_id).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A department with employees cannot be deleted.",
        )

    try:
        db.delete(department)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Department is referenced by another record and cannot be deleted.",
        ) from exc
