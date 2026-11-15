from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.v1.common import service_errors
from app.core.deps import CurrentUser, DbSession, require_permission
from app.models.leave_request import LeaveRequest
from app.models.leave_type import LeaveType
from app.schemas.leave import (
    LeaveBalanceOut,
    LeaveRequestCreate,
    LeaveRequestOut,
    LeaveRequestReview,
    LeaveTypeCreate,
    LeaveTypeOut,
    LeaveTypeUpdate,
)
from app.services import leave_service

router = APIRouter(prefix="/leave", tags=["leave"])


@router.get("/types", response_model=list[LeaveTypeOut])
def list_leave_types(
    db: DbSession, _: object = Depends(require_permission("leave", "request"))
):
    return db.scalars(select(LeaveType).order_by(LeaveType.name)).all()


@router.post("/types", response_model=LeaveTypeOut, status_code=status.HTTP_201_CREATED)
def create_leave_type(
    payload: LeaveTypeCreate,
    db: DbSession,
    _: object = Depends(require_permission("leave", "review")),
):
    row = LeaveType(**payload.model_dump())
    db.add(row)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Leave type code or name already exists."
        ) from exc
    db.refresh(row)
    return row


@router.patch("/types/{leave_type_id}", response_model=LeaveTypeOut)
def update_leave_type(
    leave_type_id: int,
    payload: LeaveTypeUpdate,
    db: DbSession,
    _: object = Depends(require_permission("leave", "review")),
):
    row = db.get(LeaveType, leave_type_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leave type not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    db.commit()
    return row


@router.post(
    "/requests", response_model=LeaveRequestOut, status_code=status.HTTP_201_CREATED
)
@service_errors
def create_leave_request(payload: LeaveRequestCreate, user: CurrentUser, db: DbSession):
    return leave_service.create_request(
        db,
        payload.employee_id,
        payload.leave_type_id,
        payload.start_date,
        payload.end_date,
        user.id,
        payload.reason,
        half_day=payload.days == Decimal("0.5"),
        start_time=payload.start_time,
        end_time=payload.end_time,
    )


@router.get("/requests", response_model=list[LeaveRequestOut])
def list_leave_requests(
    db: DbSession,
    employee_id: int | None = None,
    status_filter: str | None = None,
    _: object = Depends(require_permission("leave", "request")),
):
    stmt = (
        select(LeaveRequest)
        .options(selectinload(LeaveRequest.leave_type))
        .order_by(LeaveRequest.created_at.desc())
    )
    if employee_id is not None:
        stmt = stmt.where(LeaveRequest.employee_id == employee_id)
    if status_filter is not None:
        stmt = stmt.where(LeaveRequest.status == status_filter)
    return db.scalars(stmt).all()


@router.get("/requests/{request_id}", response_model=LeaveRequestOut)
def get_leave_request(
    request_id: int,
    db: DbSession,
    _: object = Depends(require_permission("leave", "request")),
):
    row = db.scalar(
        select(LeaveRequest)
        .options(selectinload(LeaveRequest.leave_type))
        .where(LeaveRequest.id == request_id)
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leave request not found.")
    return row


@router.post("/requests/{request_id}/review", response_model=LeaveRequestOut)
@service_errors
def review_leave_request(
    request_id: int,
    payload: LeaveRequestReview,
    user: CurrentUser,
    db: DbSession,
):
    row = db.get(LeaveRequest, request_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leave request not found.")
    return leave_service.review_request(
        db, row, user.id, payload.approved, payload.decision_note
    )


@router.post("/requests/{request_id}/cancel", response_model=LeaveRequestOut)
@service_errors
def cancel_leave_request(request_id: int, user: CurrentUser, db: DbSession):
    row = db.get(LeaveRequest, request_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leave request not found.")
    return leave_service.cancel_request(db, row, user.id)


@router.get("/balance", response_model=LeaveBalanceOut)
@service_errors
def leave_balance(
    employee_id: int,
    leave_type_id: int,
    year: int,
    db: DbSession,
    _: object = Depends(require_permission("leave", "request")),
):
    result = leave_service.leave_balance(db, employee_id, leave_type_id, year)
    return LeaveBalanceOut(
        employee_id=employee_id,
        leave_type_id=leave_type_id,
        year=year,
        allowance_days=result["allowance"],
        used_days=result["used"],
        remaining_days=result["remaining"],
    )
