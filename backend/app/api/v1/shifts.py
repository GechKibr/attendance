from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.core.deps import DbSession, require_permission
from app.models.employee_shift import EmployeeShift
from app.models.holiday import Holiday
from app.models.shift import Shift
from app.schemas.organization import HolidayCreate, HolidayOut, HolidayUpdate
from app.schemas.shift import (
    EmployeeShiftCreate,
    EmployeeShiftOut,
    ShiftCreate,
    ShiftOut,
    ShiftUpdate,
)

router = APIRouter(prefix="/scheduling", tags=["shifts"])


@router.get("/shifts", response_model=list[ShiftOut])
def list_shifts(
    db: DbSession, _: object = Depends(require_permission("shift", "read"))
):
    return db.scalars(select(Shift).order_by(Shift.name)).all()


@router.post("/shifts", response_model=ShiftOut, status_code=status.HTTP_201_CREATED)
def create_shift(
    payload: ShiftCreate,
    db: DbSession,
    _: object = Depends(require_permission("shift", "write")),
):
    row = Shift(**payload.model_dump())
    db.add(row)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Shift name already exists."
        ) from exc
    db.refresh(row)
    return row


@router.patch("/shifts/{shift_id}", response_model=ShiftOut)
def update_shift(
    shift_id: int,
    payload: ShiftUpdate,
    db: DbSession,
    _: object = Depends(require_permission("shift", "write")),
):
    row = db.get(Shift, shift_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Shift not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    db.commit()
    return row


@router.get("/assignments", response_model=list[EmployeeShiftOut])
def list_assignments(
    db: DbSession,
    employee_id: int | None = None,
    _: object = Depends(require_permission("shift", "read")),
):
    stmt = select(EmployeeShift).order_by(EmployeeShift.from_date.desc())
    if employee_id is not None:
        stmt = stmt.where(EmployeeShift.employee_id == employee_id)
    return db.scalars(stmt).all()


@router.post(
    "/assignments", response_model=EmployeeShiftOut, status_code=status.HTTP_201_CREATED
)
def create_assignment(
    payload: EmployeeShiftCreate,
    db: DbSession,
    _: object = Depends(require_permission("shift", "write")),
):
    row = EmployeeShift(**payload.model_dump())
    db.add(row)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Shift assignment overlaps an existing assignment.",
        ) from exc
    db.refresh(row)
    return row


@router.get("/holidays", response_model=list[HolidayOut])
def list_holidays(
    db: DbSession, _: object = Depends(require_permission("holiday", "read"))
):
    return db.scalars(select(Holiday).order_by(Holiday.holiday_date)).all()


@router.post(
    "/holidays", response_model=HolidayOut, status_code=status.HTTP_201_CREATED
)
def create_holiday(
    payload: HolidayCreate,
    db: DbSession,
    _: object = Depends(require_permission("holiday", "manage")),
):
    row = Holiday(**payload.model_dump())
    db.add(row)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Holiday date already exists."
        ) from exc
    db.refresh(row)
    return row


@router.patch("/holidays/{holiday_id}", response_model=HolidayOut)
def update_holiday(
    holiday_id: int,
    payload: HolidayUpdate,
    db: DbSession,
    _: object = Depends(require_permission("holiday", "manage")),
):
    row = db.get(Holiday, holiday_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Holiday not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    db.commit()
    return row
