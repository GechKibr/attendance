from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select

from app.api.v1.common import service_errors
from app.core.deps import CurrentUser, DbSession, require_permission
from app.models.employee import Employee
from app.models.enrollment_session import EnrollmentSession
from app.models.face_template import FaceTemplate
from app.models.user import User
from app.schemas.enrollment import (
    ConsentCreate,
    ConsentOut,
    EnrollmentReviewRequest,
    EnrollmentSessionOut,
    FaceTemplateOut,
)
from app.services import enrollment_service, recognition_service

router = APIRouter(prefix="/enrollment", tags=["enrollment"])


@router.post(
    "/consents", response_model=ConsentOut, status_code=status.HTTP_201_CREATED
)
@service_errors
def record_consent(payload: ConsentCreate, user: CurrentUser, db: DbSession):
    if db.get(Employee, payload.employee_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Employee not found.")
    consent = enrollment_service.record_consent(
        db,
        payload.employee_id,
        payload.policy_version,
        user.id,
        payload.document_ref,
        payload.consent_type,
    )
    db.commit()
    return consent


@router.post("/consents/{employee_id}/withdraw", response_model=dict[str, int])
@service_errors
def withdraw_consent(employee_id: int, user: CurrentUser, db: DbSession):
    deleted = enrollment_service.withdraw_consent(db, employee_id, user.id)
    db.commit()
    recognition_service.reload_matcher(db)
    return {"templates_deleted": deleted}


@router.post(
    "/sessions",
    response_model=EnrollmentSessionOut,
    status_code=status.HTTP_201_CREATED,
)
@service_errors
def start_session(employee_id: int, user: CurrentUser, db: DbSession):
    session = enrollment_service.start_session(db, employee_id, user.id)
    db.commit()
    return session


@router.get("/sessions", response_model=list[EnrollmentSessionOut])
def list_sessions(
    db: DbSession,
    employee_id: int | None = None,
    _: object = Depends(require_permission("face", "enroll")),
):
    stmt = select(EnrollmentSession).order_by(EnrollmentSession.created_at.desc())
    if employee_id is not None:
        stmt = stmt.where(EnrollmentSession.employee_id == employee_id)
    return db.scalars(stmt).all()


@router.post("/sessions/{session_id}/photos", response_model=EnrollmentSessionOut)
@service_errors
async def add_photos(
    session_id: int,
    db: DbSession,
    photos: list[UploadFile] = File(...),
    user: User = Depends(require_permission("face", "enroll")),
):
    session = db.get(EnrollmentSession, session_id)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Enrollment session not found.")
    contents = [await photo.read() for photo in photos]
    enrollment_service.add_photos(db, session, contents, user.id)
    db.commit()
    return session


@router.post("/sessions/{session_id}/submit", response_model=EnrollmentSessionOut)
@service_errors
def submit_session(
    session_id: int,
    user: CurrentUser,
    db: DbSession,
):
    session = db.get(EnrollmentSession, session_id)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Enrollment session not found.")
    result = enrollment_service.submit_for_review(db, session)
    db.commit()
    return result


@router.post("/sessions/{session_id}/review", response_model=EnrollmentSessionOut)
@service_errors
def review_session(
    session_id: int,
    payload: EnrollmentReviewRequest,
    user: CurrentUser,
    db: DbSession,
):
    session = db.get(EnrollmentSession, session_id)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Enrollment session not found.")
    result = enrollment_service.review_session(
        db, session, user.id, payload.approved, payload.notes
    )
    db.commit()
    if payload.approved:
        recognition_service.reload_matcher(db)
    return result


@router.get("/templates", response_model=list[FaceTemplateOut])
def list_templates(
    db: DbSession,
    employee_id: int | None = None,
    _: object = Depends(require_permission("face", "enroll")),
):
    stmt = select(FaceTemplate).order_by(FaceTemplate.created_at.desc())
    if employee_id is not None:
        stmt = stmt.where(FaceTemplate.employee_id == employee_id)
    return db.scalars(stmt).all()


@router.delete("/templates/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
@service_errors
def delete_template(
    template_id: int,
    user: CurrentUser,
    db: DbSession,
):
    template = db.get(FaceTemplate, template_id)
    if template is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Face template not found.")
    enrollment_service.delete_template(db, template, user.id)
    db.commit()
    recognition_service.reload_matcher(db)
