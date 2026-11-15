"""
Face enrollment rules (YuNet + SFace pipeline):
  * min 3 templates (setting), 5 kept from a guided capture, 10 ACTIVE maximum per employee
  * frames below the quality gate are rejected, near-duplicates are skipped, head poses are varied
  * every good frame is stored as its own template (no averaging); matching takes the best score
  * new templates stay INACTIVE until an admin approves the session
  * on approval, if the employee would exceed the maximum, the weakest/oldest OLD templates are
    deactivated (kept for audit, ignored by matching)
  * after ANY change here, call recognition_service.reload_matcher(db) once the transaction commits
Sync SQLAlchemy Session; with AsyncSession change execute/get/commit to awaits.
"""

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.models.consent import Consent
from app.models.enrollment_session import EnrollmentSession
from app.models.enums import ConsentType, EnrollmentStatus
from app.models.face_template import FaceTemplate
from app.services import audit_service, settings_service
from app.services.face_recognition import Candidate, face_service


class EnrollmentError(Exception):
    """Business-rule violation; map to HTTP 400/409 in the API layer."""


def _unit(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=np.float32).ravel()
    return v / (np.linalg.norm(v) + 1e-12)


# ------------------------------------------------------------------ pure logic
def select_best_frames(
    candidates: list[Candidate],
    target: int,
    min_quality: float,
    dup_similarity: float,
    existing: list[np.ndarray] | None = None,
) -> list[Candidate]:
    """Quality gate -> one best frame per head pose first -> fill with next-best distinct frames,
    skipping near-duplicates of anything already kept or already enrolled."""
    kept_vecs = [_unit(v) for v in (existing or [])]
    pool = sorted(
        (c for c in candidates if c.quality >= min_quality),
        key=lambda c: c.quality,
        reverse=True,
    )
    chosen: list[Candidate] = []

    def try_add(c: Candidate) -> None:
        if len(chosen) >= target:
            return
        v = _unit(c.embedding)
        if any(float(v @ k) >= dup_similarity for k in kept_vecs):
            return
        kept_vecs.append(v)
        chosen.append(c)

    seen_poses: set[str] = set()
    for c in pool:  # pass 1: pose diversity
        if c.pose and c.pose not in seen_poses:
            seen_poses.add(c.pose)
            try_add(c)
    for c in pool:  # pass 2: fill up
        if c not in chosen:
            try_add(c)
    return chosen


# ------------------------------------------------------------------ consent
def record_consent(
    db: Session,
    employee_id: int,
    policy_version: str,
    recorded_by: int | None,
    document_ref: str | None = None,
    consent_type: ConsentType = ConsentType.BIOMETRIC_FACE,
) -> Consent:
    consent = Consent(
        employee_id=employee_id,
        consent_type=consent_type,
        policy_version=policy_version,
        recorded_by=recorded_by,
        document_ref=document_ref,
    )
    db.add(consent)
    audit_service.log(
        db,
        recorded_by,
        "consent.grant",
        "employee",
        employee_id,
        {"type": consent_type.value, "policy": policy_version},
    )
    db.flush()
    return consent


def withdraw_consent(db: Session, employee_id: int, user_id: int | None) -> int:
    """Employee withdraws biometric consent: all face templates are DELETED and open sessions closed.
    Returns the number of templates deleted. Reload the matcher afterwards."""
    now = utcnow()
    for c in db.scalars(
        select(Consent).where(
            Consent.employee_id == employee_id,
            Consent.consent_type == ConsentType.BIOMETRIC_FACE,
            Consent.withdrawn_at.is_(None),
        )
    ):
        c.withdrawn_at = now
    for s in db.scalars(
        select(EnrollmentSession).where(
            EnrollmentSession.employee_id == employee_id,
            EnrollmentSession.status.in_(
                [EnrollmentStatus.IN_PROGRESS, EnrollmentStatus.PENDING_REVIEW]
            ),
        )
    ):
        s.status, s.completed_at = EnrollmentStatus.EXPIRED, now
    templates = db.scalars(
        select(FaceTemplate).where(FaceTemplate.employee_id == employee_id)
    ).all()
    for t in templates:
        db.delete(t)
    audit_service.log(
        db,
        user_id,
        "consent.withdraw",
        "employee",
        employee_id,
        {"templates_deleted": len(templates)},
    )
    db.flush()
    return len(templates)


# ------------------------------------------------------------------ workflow
def start_session(
    db: Session, employee_id: int, started_by: int | None
) -> EnrollmentSession:
    consent = db.scalar(
        select(Consent).where(
            Consent.employee_id == employee_id,
            Consent.consent_type == ConsentType.BIOMETRIC_FACE,
            Consent.withdrawn_at.is_(None),
        )
    )
    if consent is None:
        raise EnrollmentError("Employee has no active biometric consent.")

    open_session = db.scalar(
        select(EnrollmentSession).where(
            EnrollmentSession.employee_id == employee_id,
            EnrollmentSession.status.in_(
                [EnrollmentStatus.IN_PROGRESS, EnrollmentStatus.PENDING_REVIEW]
            ),
        )
    )
    if open_session is not None:
        raise EnrollmentError(
            "An enrollment session is already open for this employee."
        )

    session = EnrollmentSession(employee_id=employee_id, started_by=started_by)
    db.add(session)
    db.flush()
    return session


def add_candidates(
    db: Session,
    session: EnrollmentSession,
    candidates: list[Candidate],
    model_name: str,
    model_version: str,
    enrolled_by: int | None = None,
) -> list[FaceTemplate]:
    """Filter a capture burst and store the best frames as INACTIVE templates."""
    if session.status != EnrollmentStatus.IN_PROGRESS:
        raise EnrollmentError("Session is not in progress.")
    fs = settings_service.face_settings(db)

    pending = db.scalars(
        select(FaceTemplate).where(FaceTemplate.enrollment_session_id == session.id)
    ).all()
    room = fs.enroll_max - len(pending)
    if room <= 0:
        raise EnrollmentError(
            f"Session already holds the maximum of {fs.enroll_max} templates."
        )

    existing_vecs = [t.to_vector() for t in pending]
    existing_vecs += [
        t.to_vector()
        for t in db.scalars(
            select(FaceTemplate).where(
                FaceTemplate.employee_id == session.employee_id,
                FaceTemplate.is_active.is_(True),
                FaceTemplate.model_name == model_name,
                FaceTemplate.model_version == model_version,
            )
        )
    ]

    wanted = max(0, fs.enroll_target - len(pending))
    chosen = select_best_frames(
        candidates,
        target=min(wanted, room),
        min_quality=fs.min_quality,
        dup_similarity=fs.enroll_duplicate_similarity,
        existing=existing_vecs,
    )
    created = []
    for c in chosen:
        t = FaceTemplate.from_vector(
            session.employee_id,
            c.embedding,
            model_name,
            model_version,
            quality_score=c.quality,
            pose_label=c.pose,
            is_active=False,
            enrollment_session_id=session.id,
            enrolled_by=enrolled_by,
        )
        db.add(t)
        created.append(t)
    session.captured_count = len(pending) + len(created)
    db.flush()
    return created


def add_photos(
    db: Session,
    session: EnrollmentSession,
    photos: list[bytes],
    enrolled_by: int | None = None,
) -> tuple[list[FaceTemplate], dict[str, int]]:
    """Run YuNet + SFace on a capture burst, then store the best frames.
    Returns (new templates, {reject_reason: count}) so the UI can tell the operator what to fix."""
    candidates, rejected = face_service.candidates_from_photos(photos)
    created = add_candidates(
        db,
        session,
        candidates,
        face_service.model_name,
        face_service.model_version,
        enrolled_by,
    )
    return created, rejected


def submit_for_review(db: Session, session: EnrollmentSession) -> EnrollmentSession:
    fs = settings_service.face_settings(db)
    if session.status != EnrollmentStatus.IN_PROGRESS:
        raise EnrollmentError("Session is not in progress.")
    if session.captured_count < fs.enroll_min:
        raise EnrollmentError(
            f"At least {fs.enroll_min} usable templates are required (have {session.captured_count}). "
            "Capture more frames with better quality or different head poses."
        )
    session.status = EnrollmentStatus.PENDING_REVIEW
    db.flush()
    return session


def review_session(
    db: Session,
    session: EnrollmentSession,
    reviewer_id: int,
    approve: bool,
    note: str | None = None,
) -> EnrollmentSession:
    if session.status != EnrollmentStatus.PENDING_REVIEW:
        raise EnrollmentError("Session is not pending review.")
    now = utcnow()
    fs = settings_service.face_settings(db)
    new_templates = db.scalars(
        select(FaceTemplate).where(FaceTemplate.enrollment_session_id == session.id)
    ).all()

    if approve:
        if len(new_templates) < fs.enroll_min:
            raise EnrollmentError(
                f"Need at least {fs.enroll_min} templates to approve."
            )
        for t in new_templates:
            t.is_active = True
        old_active = db.scalars(
            select(FaceTemplate).where(
                FaceTemplate.employee_id == session.employee_id,
                FaceTemplate.is_active.is_(True),
                FaceTemplate.enrollment_session_id != session.id,
            )
        ).all()
        excess = len(old_active) + len(new_templates) - fs.enroll_max
        retired = []
        if excess > 0:
            old_active.sort(
                key=lambda t: (
                    t.quality_score if t.quality_score is not None else 0.0,
                    t.created_at,
                )
            )
            for t in old_active[:excess]:
                t.is_active = False
                retired.append(t.id)
        session.status = EnrollmentStatus.APPROVED
        details = {"templates": len(new_templates), "retired_template_ids": retired}
    else:
        for t in new_templates:
            db.delete(t)  # rejected biometrics are not kept
        session.status = EnrollmentStatus.REJECTED
        session.captured_count = 0
        details = {"discarded": len(new_templates)}

    session.reviewed_by, session.reviewed_at, session.completed_at, session.notes = (
        reviewer_id,
        now,
        now,
        note,
    )
    audit_service.log(
        db,
        reviewer_id,
        "face.enroll_approved" if approve else "face.enroll_rejected",
        "employee",
        session.employee_id,
        details,
    )
    db.flush()
    return session


def delete_template(db: Session, template: FaceTemplate, user_id: int | None) -> None:
    employee_id, template_id = template.employee_id, template.id
    db.delete(template)
    audit_service.log(
        db,
        user_id,
        "face.template_delete",
        "employee",
        employee_id,
        {"template_id": template_id},
    )
    db.flush()
