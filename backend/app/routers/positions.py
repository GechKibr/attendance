from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permission
from app.models.position import PositionCreate, PositionResponse, PositionUpdate
from app.schemas.employee import Employee
from app.schemas.position import Position
from app.schemas.user import User


router = APIRouter(tags=["positions"])


def position_or_404(position_id: int, db: Session) -> Position:
    position = db.get(Position, position_id)
    if position is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Position not found.",
        )
    return position


@router.get("/positions", response_model=list[PositionResponse])
def list_positions(
    _: User = Depends(require_permission("positions", "manage")),
    db: Session = Depends(get_db),
) -> list[Position]:
    return db.query(Position).order_by(Position.title).all()


@router.get("/positions/{position_id}", response_model=PositionResponse)
def get_position(
    position_id: int,
    _: User = Depends(require_permission("positions", "manage")),
    db: Session = Depends(get_db),
) -> Position:
    return position_or_404(position_id, db)


@router.post(
    "/positions",
    response_model=PositionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_position(
    payload: PositionCreate,
    _: User = Depends(require_permission("positions", "manage")),
    db: Session = Depends(get_db),
) -> Position:
    position = Position(**payload.model_dump())
    db.add(position)
    try:
        db.commit()
        db.refresh(position)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A position with this title already exists.",
        ) from exc
    return position


@router.put("/positions/{position_id}", response_model=PositionResponse)
def update_position(
    position_id: int,
    payload: PositionUpdate,
    _: User = Depends(require_permission("positions", "manage")),
    db: Session = Depends(get_db),
) -> Position:
    position = position_or_404(position_id, db)
    update_data = payload.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields were provided for update.",
        )

    for field, value in update_data.items():
        setattr(position, field, value)

    try:
        db.commit()
        db.refresh(position)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A position with this title already exists.",
        ) from exc
    return position


@router.delete(
    "/positions/{position_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_position(
    position_id: int,
    _: User = Depends(require_permission("positions", "manage")),
    db: Session = Depends(get_db),
) -> None:
    position = position_or_404(position_id, db)
    if db.query(Employee).filter(Employee.position_id == position_id).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A position assigned to employees cannot be deleted.",
        )

    try:
        db.delete(position)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Position is referenced by another record and cannot be deleted.",
        ) from exc
