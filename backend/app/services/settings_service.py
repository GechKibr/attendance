"""Runtime settings (system_settings table) with defaults from seed_data and a short cache.

Changes made through set_value() take effect immediately in this process; other worker
processes pick them up within CACHE_TTL_SECONDS.
"""
import threading
import time
from dataclasses import dataclass
from zoneinfo import ZoneInfo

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
}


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
    values = {k: v[0] for k, v in DEFAULT_SETTINGS.items()}
    for row in db.scalars(select(SystemSetting)):
        if row.key in DEFAULT_SETTINGS:
            values[row.key] = row.value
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
    return get_all(db)[key]


def describe(db: Session) -> list[dict]:
    """For the admin settings screen."""
    values = get_all(db)
    return [
        {"key": k, "value": values[k], "default": DEFAULT_SETTINGS[k][0],
         "description": DEFAULT_SETTINGS[k][1], "range": RANGES.get(k)}
        for k in sorted(DEFAULT_SETTINGS)
    ]


def _validate(key: str, value):
    if key not in DEFAULT_SETTINGS:
        raise SettingError(f"Unknown setting: {key}")
    default = DEFAULT_SETTINGS[key][0]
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
    elif isinstance(default, str):
        if not isinstance(value, str) or not value.strip():
            raise SettingError(f"{key} must be a non-empty string")
    if key in RANGES and not isinstance(value, bool):
        lo, hi = RANGES[key]
        if not lo <= value <= hi:
            raise SettingError(f"{key} must be between {lo} and {hi}")
    return value


def set_value(db: Session, key: str, value, user_id: int | None = None, ip: str | None = None):
    value = _validate(key, value)
    current = get_all(db, force=True)

    if key.startswith("face.enroll_") and key.endswith("_templates"):
        merged = {**current, key: value}
        if not merged["face.enroll_min_templates"] <= merged["face.enroll_target_templates"] <= merged["face.enroll_max_templates"]:
            raise SettingError("Enrollment limits must satisfy min <= target <= max")

    row = db.get(SystemSetting, key)
    old = current[key]
    if row is None:
        db.add(SystemSetting(key=key, value=value, description=DEFAULT_SETTINGS[key][1], updated_by=user_id))
    else:
        row.value, row.updated_by = value, user_id
    audit_service.log(db, user_id, "settings.update", "setting", key, {"old": old, "new": value}, ip)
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
