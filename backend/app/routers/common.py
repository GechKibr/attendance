from __future__ import annotations

from datetime import datetime, time, timedelta, timezone

import numpy as np
from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.schema.schema import (
    Employee as EmployeeRecord,
    FaceTemplate,
    ScanLog,
)
from app.services.face_recognition import face_service


def server_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def shift_start() -> time:
    try:
        return time.fromisoformat(settings.shift_start_time)
    except ValueError as exc:
        raise RuntimeError(
            "SHIFT_START_TIME must be a valid HH:MM or HH:MM:SS value"
        ) from exc


def attendance_status(check_in: datetime) -> str:
    start = datetime.combine(check_in.date(), shift_start())
    deadline = start + timedelta(minutes=settings.shift_grace_minutes)
    return "on_time" if check_in <= deadline else "late"


def employee_or_404(employee_id: int, db: Session) -> EmployeeRecord:
    employee = (
        db.query(EmployeeRecord)
        .filter(EmployeeRecord.id == employee_id)
        .first()
    )
    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )
    return employee


async def read_photos(photos: list[UploadFile]) -> list[bytes]:
    if len(photos) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least 3 photos are required.",
        )
    if len(photos) > settings.max_enrollment_photos:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"No more than {settings.max_enrollment_photos} "
                "enrollment photos are allowed."
            ),
        )
    photo_bytes: list[bytes] = []
    for photo in photos:
        content = await photo.read()
        if len(content) > settings.max_photo_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=(
                    f"Each photo must be no larger than "
                    f"{settings.max_photo_bytes} bytes."
                ),
            )
        if not content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Enrollment photos must not be empty.",
            )
        photo_bytes.append(content)
    return photo_bytes


def embedding_from_photos(photo_bytes: list[bytes]) -> bytes:
    try:
        return face_service.get_embedding_from_photos(photo_bytes)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


def check_duplicate_face(
    embedding_bytes: bytes,
    db: Session,
    *,
    excluded_employee_id: int | None = None,
) -> None:
    query = db.query(FaceTemplate.employee_id, FaceTemplate.embedding)
    if excluded_employee_id is not None:
        query = query.filter(FaceTemplate.employee_id != excluded_employee_id)
    templates = query.all()
    if not templates:
        return

    embedding = np.frombuffer(embedding_bytes, dtype=np.float32)
    match_id, _, result = face_service.match_embedding(
        embedding, templates
    )
    if result == "matched":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Face already enrolled under employee ID {match_id}.",
        )


def save_template(
    employee: EmployeeRecord, embedding: bytes, db: Session
) -> None:
    template = (
        db.query(FaceTemplate)
        .filter(FaceTemplate.employee_id == employee.id)
        .first()
    )
    if template is None:
        db.add(FaceTemplate(employee_id=employee.id, embedding=embedding))
    else:
        template.embedding = embedding


def identify_employee(
    photo_bytes: bytes, db: Session
) -> tuple[int | None, float, str]:
    templates = (
        db.query(FaceTemplate.employee_id, FaceTemplate.embedding)
        .join(EmployeeRecord)
        .filter(EmployeeRecord.active.is_(True))
        .all()
    )
    return face_service.identify_face(photo_bytes, templates)


def add_scan_log(
    db: Session,
    employee_id: int | None,
    score: float,
    action: str,
    result: str,
) -> ScanLog:
    scan = ScanLog(
        matched_employee_id=employee_id,
        score=score,
        action=action,
        result=result,
    )
    db.add(scan)
    return scan


async def recognize_scan(
    action: str, photo: UploadFile, db: Session
) -> tuple[int, float, ScanLog]:
    photo_bytes = await photo.read()
    employee_id, score, result = identify_employee(photo_bytes, db)
    scan = add_scan_log(db, employee_id, score, action, result)
    if result != "matched" or employee_id is None:
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Face recognition failed: {result}",
        )
    return employee_id, score, scan
