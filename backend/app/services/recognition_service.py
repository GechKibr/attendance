"""Kiosk scan flow: frames -> quality -> match -> multi-frame agreement -> (liveness) ->
cooldown -> check-in/check-out -> scan log + attendance event.

Every attempt (success or failure) writes a scan_logs row, so thresholds can be tuned from
real data (see report_service.scan_quality_report).

Decision rules (values come from system_settings via settings_service):
  * at least `face.confirm_frames` frames must be sent, and that many must agree on ONE employee
  * a frame counts only if quality >= face.min_quality and it has no issue (blur, size, light, angle)
  * per frame: best score >= face.match_threshold AND lead over the runner-up >= face.match_margin
  * a second employee matching in any frame => ambiguous (rejected)
  * scans inside `scan.cooldown_seconds` of the employee's previous punch are ignored (duplicate)
"""

import time
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import as_utc, utcnow
from app.models.attendance_event import AttendanceEvent
from app.models.attendance_record import AttendanceRecord
from app.models.device import Device
from app.models.employee import Employee
from app.models.enums import EventSource, EventType, ScanResult
from app.models.scan_log import ScanLog
from app.services import attendance_service, settings_service
from app.services.face_matcher import matcher
from app.services.face_recognition import face_service

MAX_FRAMES = 10
MAX_PAST = timedelta(days=7)
MAX_FUTURE = timedelta(minutes=2)

ISSUE_MESSAGES = {
    "blurry": "Image is blurry. Hold still and look at the camera.",
    "face_too_small": "Move closer to the camera.",
    "too_dark": "Too dark. Face the light.",
    "too_bright": "Too bright. Avoid strong backlight.",
    "off_angle": "Look straight at the camera.",
    "bad_landmarks": "Face not clearly visible.",
    "multiple_faces": "Only one person should be in front of the camera.",
    "low_quality": "Image quality too low. Look straight at the camera.",
}


class LivenessChecker(Protocol):
    """Plug in an anti-spoofing model here. YuNet + SFace alone cannot detect photo/video attacks."""

    def score(
        self, image_bytes: bytes
    ) -> float: ...  # 0..1, higher = more likely a live face


liveness_checker: LivenessChecker | None = None


def set_liveness_checker(checker: LivenessChecker | None) -> None:
    global liveness_checker
    liveness_checker = checker


@dataclass
class ScanOutcome:
    result: ScanResult
    message: str | None = None
    employee: Employee | None = None
    action: EventType | None = None
    event: AttendanceEvent | None = None
    record: AttendanceRecord | None = None
    score: float | None = None
    scan_log_id: int | None = None

    @property
    def success(self) -> bool:
        return self.result == ScanResult.SUCCESS


@dataclass
class _Verdict:
    result: ScanResult
    message: str | None = None
    employee_id: int | None = None
    score: float | None = None
    second_best: float | None = None
    quality: float | None = None
    best_frame: int = 0


# ------------------------------------------------------------------ startup / reload
def startup(db: Session) -> int:
    """Call from the FastAPI lifespan: load YuNet + SFace and the template matrix."""
    face_service.initialize()
    return matcher.load(db)


def reload_matcher(db: Session) -> int:
    """Call after enrollment approval, template deletion, consent withdrawal or employee deactivation."""
    return matcher.load(db)


# ------------------------------------------------------------------ frame evaluation
def _evaluate_frames(analyses, fs) -> _Verdict:
    matched: list[
        tuple[int, float, float | None, float, int]
    ] = []  # (employee, score, second, quality, idx)
    n_ambiguous = n_unmatched = n_no_face = n_low = n_error = 0
    best_seen: float | None = None
    low_reason: str | None = None
    unknown_msg: str | None = None

    for i, a in enumerate(analyses):
        if a.status == "no_face":
            n_no_face += 1
            continue
        if a.status != "success":
            n_error += 1
            continue
        reason = a.issues[0] if a.issues else None
        if reason is None and a.face_count > 1 and a.second_face_ratio >= 0.5:
            reason = "multiple_faces"
        if reason is None and a.quality < fs.min_quality:
            reason = "low_quality"
        if reason is not None:
            n_low += 1
            low_reason = low_reason or reason
            continue

        m = matcher.match(a.embedding, fs.match_threshold, fs.match_margin)
        if m.status in ("matched", "ambiguous", "unmatched"):
            best_seen = (
                m.best_score if best_seen is None else max(best_seen, m.best_score)
            )
        if m.status == "matched":
            matched.append(
                (m.employee_id, m.best_score, m.second_best_score, a.quality, i)
            )
        elif m.status == "ambiguous":
            n_ambiguous += 1
        else:
            n_unmatched += 1
            if m.status == "no_templates":
                unknown_msg = "No enrolled faces."

    votes = Counter(emp for emp, *_ in matched)
    if len(votes) > 1:
        return _Verdict(
            ScanResult.AMBIGUOUS_MATCH,
            "Frames matched different people.",
            score=best_seen,
        )

    if votes:
        emp, count = votes.most_common(1)[0]
        if count >= fs.confirm_frames:
            rows = [r for r in matched if r[0] == emp]
            best = max(rows, key=lambda r: r[1])
            seconds = [r[2] for r in rows if r[2] is not None]
            return _Verdict(
                ScanResult.SUCCESS,
                employee_id=emp,
                score=sum(r[1] for r in rows) / len(rows),
                second_best=max(seconds) if seconds else None,
                quality=sum(r[3] for r in rows) / len(rows),
                best_frame=best[4],
            )
        # some frames matched, but too few to confirm
        if n_ambiguous:
            return _Verdict(
                ScanResult.AMBIGUOUS_MATCH,
                "Match not consistent across frames.",
                score=best_seen,
            )
        if n_low:
            return _Verdict(
                ScanResult.LOW_QUALITY,
                ISSUE_MESSAGES.get(low_reason, "Low quality."),
                score=best_seen,
            )
        return _Verdict(
            ScanResult.UNKNOWN_FACE,
            "Match not consistent across frames.",
            score=best_seen,
        )

    if n_ambiguous:
        return _Verdict(
            ScanResult.AMBIGUOUS_MATCH,
            "Face resembles more than one employee.",
            score=best_seen,
        )
    if n_unmatched:
        return _Verdict(
            ScanResult.UNKNOWN_FACE,
            unknown_msg or "Face not recognized.",
            score=best_seen,
        )
    if n_low:
        return _Verdict(
            ScanResult.LOW_QUALITY, ISSUE_MESSAGES.get(low_reason, "Low quality.")
        )
    if n_no_face:
        return _Verdict(ScanResult.NO_FACE, "No face detected.")
    return _Verdict(ScanResult.ERROR, "Face analysis failed (is the model loaded?).")


# ------------------------------------------------------------------ main entry
def process_scan(
    db: Session,
    device: Device | None,
    frames: Sequence[bytes],
    *,
    request_id: str | None = None,
    requested_action: EventType | None = None,
    occurred_at: datetime | None = None,
    client_event_id: str | None = None,
    now: datetime | None = None,
    force_session=None,  # SessionType | None — passed to record_punch
) -> ScanOutcome:
    """Process one kiosk scan (a burst of frames). Commits. Never raises for 'normal' failures:
    inspect ScanOutcome.result instead."""
    started = time.perf_counter()
    now = now or utcnow()
    device_id = device.id if device else None

    if (
        request_id
    ):  # a retried request returns the stored answer instead of punching twice
        previous = db.scalars(
            select(ScanLog).where(ScanLog.request_id == request_id)
        ).first()
        if previous is not None:
            return _outcome_from_log(db, previous)

    fs = settings_service.face_settings(db)

    def finish(result: ScanResult, message: str | None = None, **fields) -> ScanOutcome:
        log = ScanLog(
            device_id=device_id,
            result=result,
            message=message,
            request_id=request_id,
            threshold_used=fs.match_threshold,
            processing_ms=int((time.perf_counter() - started) * 1000),
            **{
                k: v
                for k, v in fields.items()
                if k
                in (
                    "matched_employee_id",
                    "score",
                    "second_best_score",
                    "liveness_score",
                    "quality_score",
                    "action",
                )
            },
        )
        db.add(log)
        db.flush()
        return log

    punch_time = as_utc(occurred_at) if occurred_at else now
    if punch_time > now + MAX_FUTURE or punch_time < now - MAX_PAST:
        log = finish(ScanResult.ERROR, "Scan time is outside the accepted range.")
        db.commit()
        return ScanOutcome(ScanResult.ERROR, log.message, scan_log_id=log.id)

    frames = list(frames)[:MAX_FRAMES]
    if len(frames) < fs.confirm_frames:
        log = finish(
            ScanResult.ERROR, f"At least {fs.confirm_frames} frames are required."
        )
        db.commit()
        return ScanOutcome(ScanResult.ERROR, log.message, scan_log_id=log.id)

    verdict = _evaluate_frames([face_service.analyze(f) for f in frames], fs)
    if verdict.result != ScanResult.SUCCESS:
        log = finish(verdict.result, verdict.message, score=verdict.score)
        db.commit()
        return ScanOutcome(
            verdict.result, verdict.message, score=verdict.score, scan_log_id=log.id
        )

    emp_id, score = verdict.employee_id, verdict.score
    common = {
        "score": score,
        "second_best_score": verdict.second_best,
        "quality_score": verdict.quality,
    }

    # --- liveness (optional) ---
    liveness_score = None
    if fs.liveness_enabled:
        if liveness_checker is None:
            log = finish(
                ScanResult.ERROR,
                "Liveness is enabled but no checker is configured.",
                **common,
            )
            db.commit()
            return ScanOutcome(ScanResult.ERROR, log.message, scan_log_id=log.id)
        liveness_score = float(liveness_checker.score(frames[verdict.best_frame]))
        common["liveness_score"] = liveness_score
        if liveness_score < fs.liveness_threshold:
            log = finish(
                ScanResult.LIVENESS_FAILED,
                "Live face not confirmed.",
                matched_employee_id=emp_id,
                **common,
            )
            db.commit()
            return ScanOutcome(
                ScanResult.LIVENESS_FAILED, log.message, score=score, scan_log_id=log.id
            )

    # --- employee still allowed? ---
    employee = db.get(Employee, emp_id)
    if employee is None or not employee.active:
        log = finish(
            ScanResult.INACTIVE_EMPLOYEE,
            "Employee is not active.",
            matched_employee_id=emp_id,
            **common,
        )
        db.commit()
        return ScanOutcome(
            ScanResult.INACTIVE_EMPLOYEE, log.message, score=score, scan_log_id=log.id
        )

    # --- cooldown ---
    last = db.scalars(
        select(AttendanceEvent)
        .where(
            AttendanceEvent.employee_id == emp_id,
            AttendanceEvent.occurred_at <= punch_time,
        )
        .order_by(AttendanceEvent.occurred_at.desc())
        .limit(1)
    ).first()
    if last is not None and (punch_time - as_utc(last.occurred_at)) < timedelta(
        seconds=fs.cooldown_seconds
    ):
        log = finish(
            ScanResult.DUPLICATE,
            "Already recorded a moment ago.",
            matched_employee_id=emp_id,
            **common,
        )
        db.commit()
        return ScanOutcome(
            ScanResult.DUPLICATE,
            log.message,
            employee=employee,
            score=score,
            scan_log_id=log.id,
        )

    # --- check-in or check-out ---
    # Resolve session first so we can pass session context to next_event_type
    work_date, session_type = attendance_service.resolve_session(
        db, punch_time, force_session=force_session
    )
    record_check = attendance_service._get_record(db, emp_id, work_date, session_type)
    action = (
        EventType.CHECK_IN
        if record_check is None or record_check.check_in is None
        else EventType.CHECK_OUT
    )
    if requested_action is not None and requested_action != action:
        if requested_action == EventType.CHECK_IN:
            log = finish(
                ScanResult.DUPLICATE,
                "Already checked in.",
                matched_employee_id=emp_id,
                action=requested_action,
                **common,
            )
            db.commit()
            return ScanOutcome(
                ScanResult.DUPLICATE,
                log.message,
                employee=employee,
                action=requested_action,
                score=score,
                scan_log_id=log.id,
            )
        log = finish(
            ScanResult.ERROR,
            "No check-in recorded for this work day.",
            matched_employee_id=emp_id,
            action=requested_action,
            **common,
        )
        db.commit()
        return ScanOutcome(
            ScanResult.ERROR,
            log.message,
            employee=employee,
            action=requested_action,
            score=score,
            scan_log_id=log.id,
        )

    log = finish(
        ScanResult.SUCCESS, None, matched_employee_id=emp_id, action=action, **common
    )
    event, record, _ = attendance_service.record_punch(
        db,
        emp_id,
        punch_time,
        event_type=action,
        source=EventSource.FACE,
        device_id=device_id,
        scan_log_id=log.id,
        match_score=score,
        client_event_id=client_event_id,
        force_session=force_session,
    )
    db.commit()
    return ScanOutcome(
        ScanResult.SUCCESS, None, employee, action, event, record, score, log.id
    )


def _outcome_from_log(db: Session, log: ScanLog) -> ScanOutcome:
    employee = (
        db.get(Employee, log.matched_employee_id) if log.matched_employee_id else None
    )
    event = db.scalars(
        select(AttendanceEvent).where(AttendanceEvent.scan_log_id == log.id)
    ).first()
    record = (
        db.get(AttendanceRecord, event.record_id) if event and event.record_id else None
    )
    return ScanOutcome(
        log.result, log.message, employee, log.action, event, record, log.score, log.id
    )
