from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.employee import (
    EmployeeCreate,
    EmployeeResponse,
    EmployeeUpdate,
)
from app.schema.schema import Employee as EmployeeRecord, FaceTemplate

from .common import (
    check_duplicate_face,
    embedding_from_photos,
    employee_or_404,
    read_photos,
    save_template,
    server_now,
)

router = APIRouter(tags=["employees"])


@router.post(
    "/api/employees",
    response_model=dict[str, int | str],
    status_code=status.HTTP_201_CREATED,
)
async def enroll_employee(
    employee: Annotated[EmployeeCreate, Depends(EmployeeCreate.as_form)],
    photos: Annotated[list[UploadFile], File(...)],
    db: Session = Depends(get_db),
) -> dict[str, int | str]:
    if (
        db.query(EmployeeRecord)
        .filter(EmployeeRecord.employee_code == employee.employee_code)
        .first()
        is not None
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee code already exists.",
        )

    photo_bytes = await read_photos(photos)
    embedding = embedding_from_photos(photo_bytes)
    check_duplicate_face(embedding, db)

    new_employee = EmployeeRecord(
        employee_code=employee.employee_code,
        full_name=employee.full_name,
        department=employee.department,
        email=str(employee.email),
        consent_at=server_now(),
    )
    db.add(new_employee)
    try:
        db.flush()
        save_template(new_employee, embedding, db)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee code already exists.",
        ) from exc

    return {
        "message": "Employee successfully enrolled",
        "employee_id": new_employee.id,
    }


@router.get("/api/employees", response_model=list[EmployeeResponse])
def list_employees(
    include_inactive: bool = False, db: Session = Depends(get_db)
) -> list[EmployeeRecord]:
    query = db.query(EmployeeRecord)
    if not include_inactive:
        query = query.filter(EmployeeRecord.active.is_(True))
    return query.order_by(EmployeeRecord.employee_code).all()


@router.get("/api/employees/{employee_id}", response_model=EmployeeResponse)
def get_employee(
    employee_id: int, db: Session = Depends(get_db)
) -> EmployeeRecord:
    return employee_or_404(employee_id, db)


@router.put("/api/employees/{employee_id}", response_model=EmployeeResponse)
def update_employee(
    employee_id: int,
    employee: EmployeeUpdate,
    db: Session = Depends(get_db),
) -> EmployeeRecord:
    record = employee_or_404(employee_id, db)
    duplicate = (
        db.query(EmployeeRecord)
        .filter(
            EmployeeRecord.employee_code == employee.employee_code,
            EmployeeRecord.id != employee_id,
        )
        .first()
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee code already exists.",
        )

    record.employee_code = employee.employee_code
    record.full_name = employee.full_name
    record.department = employee.department
    record.email = str(employee.email)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee code already exists.",
        ) from exc
    db.refresh(record)
    return record


@router.delete("/api/employees/{employee_id}")
def deactivate_employee(
    employee_id: int, db: Session = Depends(get_db)
) -> dict[str, str]:
    record = employee_or_404(employee_id, db)
    record.active = False
    template = (
        db.query(FaceTemplate)
        .filter(FaceTemplate.employee_id == employee_id)
        .first()
    )
    if template is not None:
        db.delete(template)
    db.commit()
    return {"message": "Employee deactivated and face template removed."}


@router.post("/api/employees/{employee_id}/faces")
async def reenroll_employee(
    employee_id: int,
    photos: Annotated[list[UploadFile], File(...)],
    db: Session = Depends(get_db),
) -> dict[str, int | str]:
    record = employee_or_404(employee_id, db)
    if not record.active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Inactive employees cannot be re-enrolled.",
        )

    photo_bytes = await read_photos(photos)
    embedding = embedding_from_photos(photo_bytes)
    check_duplicate_face(
        embedding,
        db,
        excluded_employee_id=employee_id,
    )
    try:
        save_template(record, embedding, db)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not replace the face template.",
        ) from exc
    return {"message": "Face template replaced.", "employee_id": record.id}
