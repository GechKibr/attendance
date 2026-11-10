
from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permission
from app.models.shift import ShiftAssignmentCreate, ShiftCreate, ShiftResponse
from app.schemas import EmployeeShift, Shift,Employee,User


router = APIRouter(tags=["shifts"])



def shift_or_404(shift_id: int, db: Session) -> Shift:
    shift = db.query(Shift).filter(Shift.id == shift_id).first()

    if shift is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shift not found.",
        )

    return shift


def employee_or_404(employee_id: int, db: Session) -> Employee:
    employee = (
        db.query(Employee)
        .filter(Employee.id == employee_id)
        .first()
    )

    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )

    return employee


def manager_or_403(user: User, db: Session) -> Employee:
    """Return the employee record linked to a manager."""

    if user.employee_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Manager account is not linked to an employee.",
        )

    manager = (
        db.query(Employee)
        .filter(
            Employee.id == user.employee_id,
            Employee.active.is_(True),
        )
        .first()
    )

    if manager is None or manager.department_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Manager employee record or department not found.",
        )

    return manager


def ensure_employee_read_access(
    employee: Employee,
    user: User,
    db: Session,
) -> None:
    """HR can read all employees; managers can read their department."""

    if user.has_role("hr_admin"):
        return

    if not user.has_role("manager"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this employee.",
        )

    manager = manager_or_403(user, db)

    if employee.department_id != manager.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only access employees in your department.",
        )


def validate_working_days(working_days: list[int]) -> None:
    if not working_days:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one working day must be selected.",
        )

    if any(day not in range(7) for day in working_days):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="working_days must contain values from 0 to 6.",
        )

    if len(working_days) != len(set(working_days)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="working_days cannot contain duplicate values.",
        )


def assignment_overlaps(
    employee_id: int,
    from_date: date,
    to_date: date | None,
    db: Session,
) -> bool:
    """
    Check whether an employee already has an assignment
    that overlaps the requested date range.

    Date ranges are inclusive.
    """

    query = db.query(EmployeeShift).filter(
        EmployeeShift.employee_id == employee_id,
        or_(
            EmployeeShift.to_date.is_(None),
            EmployeeShift.to_date >= from_date,
        ),
    )

    if to_date is not None:
        query = query.filter(
            EmployeeShift.from_date <= to_date
        )

    return query.first() is not None


def assignment_to_dict(
    assignment: EmployeeShift,
) -> dict[str, Any]:
    return {
        "employee_id": assignment.employee_id,
        "shift_id": assignment.shift_id,
        "from_date": assignment.from_date,
        "to_date": assignment.to_date,
    }




@router.get(
    "/shifts",
    response_model=list[ShiftResponse],
)
def list_shifts(
    _: User = Depends(
        require_permission("shifts", "manage")
    ),
    db: Session = Depends(get_db),
) -> list[Shift]:

    return (
        db.query(Shift)
        .order_by(Shift.name)
        .all()
    )




@router.post(
    "/shifts",
    response_model=ShiftResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_shift(
    payload: ShiftCreate,
    _: User = Depends(require_permission("shifts", "manage")),
    db: Session = Depends(get_db),
) -> Shift:

    validate_working_days(payload.working_days)

    shift = Shift(**payload.model_dump())

    try:
        db.add(shift)
        db.commit()
        db.refresh(shift)

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A shift with this name or another unique value already exists.",
        ) from exc

    return shift




@router.put(
    "/shifts/{shift_id}",
    response_model=ShiftResponse,
)
def update_shift(
    shift_id: int,
    payload: ShiftCreate,
    _: User = Depends(require_permission("shifts", "manage")),
    db: Session = Depends(get_db),
) -> Shift:

    shift = shift_or_404(shift_id, db)

    validate_working_days(payload.working_days)

    update_data = payload.model_dump()

    for field, value in update_data.items():
        setattr(shift, field, value)

    try:
        db.commit()
        db.refresh(shift)

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Shift name conflicts with an existing shift.",
        ) from exc

    return shift




@router.delete(
    "/shifts/{shift_id}",
    response_model=dict[str, str],
)
def delete_shift(
    shift_id: int,
    _: User = Depends(require_permission("shifts", "manage")),
    db: Session = Depends(get_db),
) -> dict[str, str]:

    shift = shift_or_404(shift_id, db)

    assignment_exists = (
        db.query(EmployeeShift)
        .filter(EmployeeShift.shift_id == shift_id)
        .first()
    )

    if assignment_exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This shift has assignment history and cannot be deleted.",
        )

    try:
        db.delete(shift)
        db.commit()

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Shift is referenced by another record and cannot be deleted.",
        ) from exc

    return {"message": "Shift deleted successfully."}




@router.put(
    "/employees/{employee_id}/shift",
    response_model=dict[str, str | int | date | None],
)
def assign_shift(
    employee_id: int,
    payload: ShiftAssignmentCreate,
    _: User = Depends(require_permission("shifts", "manage")),
    db: Session = Depends(get_db),
) -> dict[str, str | int | date | None]:

    employee = employee_or_404(employee_id, db)

    if not employee.active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot assign a shift to an inactive employee.",
        )

    shift_or_404(payload.shift_id, db)

    if payload.to_date is not None and payload.to_date < payload.from_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="to_date must be on or after from_date.",
        )

    if assignment_overlaps(
        employee_id=employee_id,
        from_date=payload.from_date,
        to_date=payload.to_date,
        db=db,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This employee already has a shift assignment during the requested dates.",
        )

    assignment = EmployeeShift(
        employee_id=employee_id,
        shift_id=payload.shift_id,
        from_date=payload.from_date,
        to_date=payload.to_date,
    )

    try:
        db.add(assignment)
        db.commit()

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create shift assignment.",
        ) from exc

    return {
        "message": "Shift assigned successfully.",
        "employee_id": employee_id,
        "shift_id": payload.shift_id,
        "from_date": payload.from_date,
        "to_date": payload.to_date,
    }




@router.get(
    "/employees/{employee_id}/shifts",
    response_model=list[dict[str, Any]],
)
def list_employee_shifts(
    employee_id: int,
    user: User = Depends(
        require_permission("shifts", "manage")
    ),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:

    employee = employee_or_404(employee_id, db)

    ensure_employee_read_access(
        employee=employee,
        user=user,
        db=db,
    )

    assignments = (
        db.query(EmployeeShift)
        .filter(EmployeeShift.employee_id == employee_id)
        .order_by(EmployeeShift.from_date.desc())
        .all()
    )

    return [
        assignment_to_dict(assignment)
        for assignment in assignments
    ]
