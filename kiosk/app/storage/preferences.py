import logging

from pydantic import ValidationError
from PySide6.QtCore import QSettings

from app.config import Settings

logger = logging.getLogger(__name__)

# Non-secret fields that may be persisted. ``None`` means "string".
# Secrets (device key, admin PIN) are deliberately absent.
_FIELDS: dict[str, type | None] = {
    "organization_name": None,
    "api_base_url": None,
    "device_id": None,
    "camera_index": int,
    "camera_width": int,
    "camera_height": int,
    "camera_mirror": bool,
    "heartbeat_interval_seconds": int,
    "request_timeout_seconds": float,
    "upload_timeout_seconds": float,
    "idle_timeout_seconds": int,
    "auto_sync_enabled": bool,
    "fullscreen": bool,
    "sound_enabled": bool,
    "notifications_enabled": bool,
    "preview_enabled": bool,
}

_MISSING = object()


class KioskPreferences:
    """Persist non-secret kiosk preferences using the desktop settings store."""

    def __init__(self) -> None:
        self._settings = QSettings("Attendance", "Attendance Kiosk")

    def apply_to(self, settings: Settings) -> Settings:
        """Overlay saved preferences. Environment-provided values always win."""
        overrides = {}
        for key, converter in _FIELDS.items():
            if key in settings.model_fields_set:
                continue
            value = self._value(key, _MISSING, converter)
            if value is not _MISSING:
                overrides[key] = value
        if not overrides:
            return settings
        try:
            # Re-validate so a corrupt saved value cannot bypass constraints.
            return Settings(**{**settings.model_dump(), **overrides})
        except ValidationError:
            logger.warning("Ignoring invalid saved preferences")
            return settings

    def save(self, settings: Settings) -> None:
        for key in _FIELDS:
            self._settings.setValue(key, getattr(settings, key))
        self._settings.sync()

    def set_value(self, key: str, value) -> None:
        if key not in _FIELDS:
            raise KeyError(key)
        self._settings.setValue(key, value)
        self._settings.sync()

    def clear(self) -> None:
        self._settings.clear()
        self._settings.sync()

    def _value(self, key: str, default, converter=None):
        value = self._settings.value(key, None)
        if value is None:
            return default
        if converter is None:
            return str(value)
        try:
            if converter is bool:
                return str(value).lower() in {"1", "true", "yes", "on"}
            return converter(value)
        except (TypeError, ValueError):
            return default
