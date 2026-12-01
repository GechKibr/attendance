"""Runtime settings from the system_settings table with a short cache.

Changes made through set_value() take effect immediately in this process; other worker
processes pick them up within CACHE_TTL_SECONDS.
"""

import re
import threading
import time
from dataclasses import dataclass
from datetime import time as dtime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.seed_data import DEFAULT_SETTINGS
from app.models.system_setting import SystemSetting
from app.services import audit_service

CACHE_TTL_SECONDS = 30

# inclusive (min, max) for numeric settings
RANGES: dict[str, tuple[float, float]] = {
    "face.match_threshold": (0.0, 1.0),
    "face.match_margin": (0.0, 1.0),
    "face.liveness_threshold": (0.0, 1.0),
    "face.min_quality": (0.0, 1.0),
    "face.confirm_frames": (1, 10),
    "face.enroll_min_templates": (1, 10),
    "face.enroll_target_templates": (1, 10),
    "face.enroll_max_templates": (1, 20),
    "face.enroll_duplicate_similarity": (0.5, 1.0),
    "scan.cooldown_seconds": (0, 86_400),
    "retention.scan_log_days": (1, 3650),
    "retention.snapshot_days": (1, 3650),
    "retention.heartbeat_days": (1, 3650),
    "attendance.half_day_minutes": (0, 1440),
    "attendance.grace_minutes": (0, 120),
    "attendance.lunch_break_minutes": (0, 480),
}

# Settings whose value is a time string "HH:MM"
_TIME_SETTINGS = {
    "attendance.morning_start",
    "attendance.morning_end",
    "attendance.afternoon_start",
    "attendance.afternoon_end",
}

_TIME_RE = re.compile(r"^\d{2}:\d{2}$")


class SettingError(ValueError):
    """Unknown key / wrong type / out of range. Map to HTTP 422 in the API layer."""


_lock = threading.Lock()
_cache: dict[str, object] = {}
_loaded_at: float = 0.0


def clear_cache() -> None:
    global _cache, _loaded_at
    with _lock:
        _cache, _loaded_at = {}, 0.0


def _refresh(db: Session) -> dict[str, object]:
    global _cache, _loaded_at
    values: dict[str, object] = {
        row.key: row.value for row in db.scalars(select(SystemSetting))
    }
    with _lock:
        _cache, _loaded_at = values, time.monotonic()
    return values


def get_all(db: Session, force: bool = False) -> dict[str, object]:
    with _lock:
        fresh = _cache and (time.monotonic() - _loaded_at) < CACHE_TTL_SECONDS
        if fresh and not force:
            return dict(_cache)
    return dict(_refresh(db))


def get(db: Session, key: str):
    if key not in DEFAULT_SETTINGS:
        raise SettingError(f"Unknown setting: {key}")
    values = get_all(db)
    if key not in values:
        raise SettingError(f"Setting is not initialized: {key}")
    return values[key]


def describe(db: Session) -> list[dict]:
    """For the admin settings screen."""
    rows = db.scalars(select(SystemSetting).order_by(SystemSetting.key))
    return [
        {
            "key": row.key,
            "value": row.value,
            "default": DEFAULT_SETTINGS.get(row.key, (None, ""))[0],
            "description": row.description
            or DEFAULT_SETTINGS.get(row.key, (None, ""))[1],
            "range": RANGES.get(row.key),
        }
        for row in rows
    ]


def _validate(key: str, value):
    if key not in DEFAULT_SETTINGS:
        raise SettingError(f"Unknown setting: {key}")
    default = DEFAULT_SETTINGS[key][0]

    # Time string settings ("HH:MM")
    if key in _TIME_SETTINGS:
        if not isinstance(value, str) or not _TIME_RE.match(value.strip()):
            raise SettingError(f"{key} must be a time string in HH:MM format")
        h, m = value.strip().split(":")
        if not (0 <= int(h) <= 23 and 0 <= int(m) <= 59):
            raise SettingError(f"{key} must be a valid time (00:00 – 23:59)")
        return value.strip()

    if isinstance(default, bool):
        if not isinstance(value, bool):
            raise SettingError(f"{key} must be true or false")
    elif isinstance(default, int):
        if isinstance(value, bool) or not isinstance(value, int):
            raise SettingError(f"{key} must be a whole number")
    elif isinstance(default, float):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SettingError(f"{key} must be a number")
        value = float(value)
    elif isinstance(default, str) and (not isinstance(value, str) or not value.strip()):
        raise SettingError(f"{key} must be a non-empty string")
    if key in RANGES and not isinstance(value, bool):
        lo, hi = RANGES[key]
        if not lo <= value <= hi:
            raise SettingError(f"{key} must be between {lo} and {hi}")
    return value


def set_value(
    db: Session, key: str, value, user_id: int | None = None, ip: str | None = None
):
    value = _validate(key, value)
    persisted = get_all(db, force=True)
    current = {
        **{key: default for key, (default, _) in DEFAULT_SETTINGS.items()},
        **persisted,
    }

    if key.startswith("face.enroll_") and key.endswith("_templates"):
        merged = {**current, key: value}
        if (
            not merged["face.enroll_min_templates"]
            <= merged["face.enroll_target_templates"]
            <= merged["face.enroll_max_templates"]
        ):
            raise SettingError("Enrollment limits must satisfy min <= target <= max")

    # Cross-validate session times: morning must end before afternoon starts
    if key in _TIME_SETTINGS:
        merged = {**current, key: value}
        m_end = merged.get("attendance.morning_end", "12:00")
        a_start = merged.get("attendance.afternoon_start", "13:30")
        if m_end >= a_start:
            raise SettingError(
                "Morning session end must be before afternoon session start"
            )

    row = db.get(SystemSetting, key)
    old = persisted.get(key)
    if row is None:
        db.add(
            SystemSetting(
                key=key,
                value=value,
                description=DEFAULT_SETTINGS[key][1],
                updated_by=user_id,
            )
        )
    else:
        row.value, row.updated_by = value, user_id
    audit_service.log(
        db, user_id, "settings.update", "setting", key, {"old": old, "new": value}, ip
    )
    db.commit()
    _refresh(db)
    return value


@dataclass(frozen=True)
class FaceSettings:
    match_threshold: float
    match_margin: float
    liveness_enabled: bool
    liveness_threshold: float
    min_quality: float
    confirm_frames: int
    cooldown_seconds: int
    enroll_min: int
    enroll_target: int
    enroll_max: int
    enroll_duplicate_similarity: float


def face_settings(db: Session) -> FaceSettings:
    s = get_all(db)
    return FaceSettings(
        match_threshold=float(s["face.match_threshold"]),
        match_margin=float(s["face.match_margin"]),
        liveness_enabled=bool(s["face.liveness_enabled"]),
        liveness_threshold=float(s["face.liveness_threshold"]),
        min_quality=float(s["face.min_quality"]),
        confirm_frames=int(s["face.confirm_frames"]),
        cooldown_seconds=int(s["scan.cooldown_seconds"]),
        enroll_min=int(s["face.enroll_min_templates"]),
        enroll_target=int(s["face.enroll_target_templates"]),
        enroll_max=int(s["face.enroll_max_templates"]),
        enroll_duplicate_similarity=float(s["face.enroll_duplicate_similarity"]),
    )


@dataclass(frozen=True)
class SessionSchedule:
    """Times read from system_settings for the two daily attendance sessions."""

    morning_start: dtime
    morning_end: dtime
    afternoon_start: dtime
    afternoon_end: dtime
    grace_minutes: int
    lunch_break_minutes: int


def _parse_time(value: str) -> dtime:
    h, m = value.split(":")
    return dtime(int(h), int(m))


def session_schedule(db: Session) -> SessionSchedule:
    """Return the current two-session schedule from settings (cached for 30 s)."""
    s = get_all(db)
    return SessionSchedule(
        morning_start=_parse_time(str(s.get("attendance.morning_start", "08:30"))),
        morning_end=_parse_time(str(s.get("attendance.morning_end", "12:00"))),
        afternoon_start=_parse_time(str(s.get("attendance.afternoon_start", "13:30"))),
        afternoon_end=_parse_time(str(s.get("attendance.afternoon_end", "17:30"))),
        grace_minutes=int(s.get("attendance.grace_minutes", 15)),
        lunch_break_minutes=int(s.get("attendance.lunch_break_minutes", 90)),
    )
