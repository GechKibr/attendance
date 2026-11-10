
from __future__ import annotations

from typing import Literal, Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.security import (
    get_current_user,
    require_permission,
    has_role,
)

from app.schemas.user import User
from app.schemas.attendance import (
    AttendanceCorrection,
    AttendanceRecord,
)

from app.models.correction import (
    CorrectionCreate,
    CorrectionDecision,
    CorrectionResponse,
)

from app.schemas.employee import Employee

from app.services.corrections import (
    corrections_visible_to_manager,
    apply_correction_decision,
)


router = APIRouter(
    prefix="/api/corrections",
    tags=["Attendance Corrections"],
)


CorrectionStatus = Literal[
    "pending",
    "approved",
    "rejected",
]


# --------------------------------------------------
# CREATE CORRECTION
# --------------------------------------------------

@router.post(
    "",
    response_model=CorrectionResponse,
    status_code=status.HTTP_201_CREATED,
)
def request_correction(
    payload: CorrectionCreate,
    user: User = Depends(require_permission("corrections", "create")),
    db: Session = Depends(get_db),
) -> AttendanceCorrection:

    try:
        # Lock the attendance record to serialize
        # correction requests for the same record.
        record = (
            db.query(AttendanceRecord)
            .filter(
                AttendanceRecord.id == payload.record_id
            )
            .with_for_update()
            .first()
        )

        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Attendance record not found.",
            )

        # Employees can only correct their own records.
        if has_role(user, "employee"):
            if (
                user.employee_id is None
                or record.employee_id != user.employee_id
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You can only correct your own attendance records.",
                )

        # Prevent duplicate pending corrections.
        existing = (
            db.query(AttendanceCorrection)
            .filter(
                AttendanceCorrection.record_id == record.id,
                AttendanceCorrection.status == "pending",
            )
            .first()
        )

        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A pending correction already exists.",
            )

        correction = AttendanceCorrection(
            **payload.model_dump(),
            requested_by=user.id,
            status="pending",
        )

        db.add(correction)
        db.commit()
        db.refresh(correction)

        return correction

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A pending correction already exists.",
        )

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to submit attendance correction.",
        )


# --------------------------------------------------
# LIST CORRECTIONS
# --------------------------------------------------

@router.get(
    "",
    response_model=list[CorrectionResponse],
)
def list_corrections(
    status_filter: CorrectionStatus | None = Query(
        default=None,
        alias="status",
    ),
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    user: User = Depends(
        require_permission("corrections", "read")
    ),
    db: Session = Depends(get_db),
) -> list[AttendanceCorrection]:

    query = (
        db.query(AttendanceCorrection)
        .options(
            joinedload(AttendanceCorrection.record)
        )
    )

    if status_filter is not None:
        query = query.filter(
            AttendanceCorrection.status == status_filter
        )

    # Managers must only see corrections
    # belonging to their department.
    if has_role(user, "manager"):
        if user.employee_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Manager account has no linked employee record.",
            )

        query = corrections_visible_to_manager(
            query=query,
            manager_id=user.employee_id,
            db=db,
        )

    return (
        query
        .order_by(AttendanceCorrection.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


# --------------------------------------------------
# APPROVE / REJECT CORRECTION
# --------------------------------------------------

@router.patch(
    "/{correction_id}",
    response_model=CorrectionResponse,
)
def decide_correction(
    correction_id: int,
    payload: CorrectionDecision,
    user: User = Depends(
        require_permission("corrections", "update")
    ),
    db: Session = Depends(get_db),
) -> AttendanceCorrection:

    try:
        correction = (
            db.query(AttendanceCorrection)
            .filter(
                AttendanceCorrection.id == correction_id
            )
            .with_for_update()
            .first()
        )

        if correction is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Correction not found.",
            )

        if correction.status != "pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This correction has already been decided.",
            )

        if has_role(user, "manager"):
            if user.employee_id is None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Manager account has no linked employee record.",
                )

            # Recheck department authorization at decision time.
            scoped_query = corrections_visible_to_manager(
                query=db.query(AttendanceCorrection).filter(
                    AttendanceCorrection.id == correction_id
                ),
                manager_id=user.employee_id,
                db=db,
            )

            if scoped_query.first() is None:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You cannot review corrections outside your department.",
                )

        # Delegate the complete business transaction.
        result = apply_correction_decision(
            correction=correction,
            decision=payload.status,
            decision_note=payload.decision_note,
            reviewer_id=user.id,
            db=db,
        )

        db.commit()
        db.refresh(result)

        return result

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The correction could not be applied because of a database conflict.",
        )

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process attendance correction.",
        )
