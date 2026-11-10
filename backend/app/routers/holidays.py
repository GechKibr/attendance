from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.holiday import HolidayCreate, HolidayResponse
from app.schemas.organization import Holiday
from app.schemas.user import User
from app.core.security import require_permission

router = APIRouter(tags=["Holidays"])
hr_only = Depends(require_permission("holidays", "manage"))
reviewer = Depends(require_permission("holidays", "manage"))




@router.get("/holidays", response_model=list[HolidayResponse])
def list_holidays(_: User = hr_only, db: Session = Depends(get_db)) -> list[Holiday]:
    return db.query(Holiday).order_by(Holiday.holiday_date).all()


@router.post("/holidays", response_model=HolidayResponse, status_code=status.HTTP_201_CREATED)
def create_holiday(
    payload: HolidayCreate, _: User = hr_only, db: Session = Depends(get_db)
) -> Holiday:
    holiday = Holiday(**payload.model_dump())
    db.add(holiday)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A holiday already exists for that date.") from exc
    db.refresh(holiday)
    return holiday


@router.delete("/holidays/{holiday_id}")
def delete_holiday(
    holiday_id: int, _: User = hr_only, db: Session = Depends(get_db)
) -> dict[str, str]:
    holiday = db.query(Holiday).filter(Holiday.id == holiday_id).first()
    if holiday is None:
        raise HTTPException(status_code=404, detail="Holiday not found.")
    db.delete(holiday)
    db.commit()
    return {"message": "Holiday removed."}
