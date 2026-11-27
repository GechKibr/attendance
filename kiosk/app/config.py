from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class Settings(BaseSettings):
    """Non-secret kiosk configuration loaded from environment variables.

    Every field can be set with a ``KIOSK_`` prefixed variable, e.g.
    ``KIOSK_API_BASE_URL``. Environment values win over saved preferences.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="KIOSK_",
        extra="ignore",
        case_sensitive=False,
    )

    # Identity / backend
    organization_name: str = "Attendance"
    device_name: str = "Front Desk Kiosk"
    api_base_url: str = "http://127.0.0.1:8000"
    allow_insecure_http: bool = False
    device_id: str = ""

    # Camera
    camera_index: int = Field(default=0, ge=0)
    camera_width: int = Field(default=1280, ge=320)
    camera_height: int = Field(default=720, ge=240)
    camera_mirror: bool = True
    frame_sample_interval_seconds: float = Field(default=0.3, gt=0)

    # Networking
    heartbeat_interval_seconds: int = Field(default=30, ge=5)
    request_timeout_seconds: float = Field(default=10.0, gt=0)
    upload_timeout_seconds: float = Field(default=30.0, gt=0)

    # Offline queue (stores captured frames on disk until they can be sent)
    auto_sync_enabled: bool = True
    offline_queue_max_events: int = Field(default=100, ge=1)
    offline_queue_ttl_seconds: int = Field(default=86400, ge=60)

    # UI / kiosk behaviour
    fullscreen: bool = True
    preview_enabled: bool = True
    sound_enabled: bool = True
    notifications_enabled: bool = True  # reserved, not wired up yet
    idle_timeout_seconds: int = Field(default=60, ge=0)  # reserved, not wired up yet
    result_display_seconds: int = Field(default=8, ge=0)
    show_employee_id: bool = False
    # Empty = exiting fullscreen is not PIN protected. Set it for real kiosks.
    admin_pin: str = ""

    log_level: str = "INFO"
    config_directory: Path = Path("~/.config/attendance-kiosk").expanduser()

    @field_validator("api_base_url")
    @classmethod
    def normalize_api_base_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        if not value:
            raise ValueError("KIOSK_API_BASE_URL must not be empty")
        return value

    @model_validator(mode="after")
    def require_secure_transport(self) -> "Settings":
        parsed = urlparse(self.api_base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("KIOSK_API_BASE_URL must be an http(s) URL")
        is_local = parsed.hostname in _LOCAL_HOSTS
        if parsed.scheme == "http" and not is_local and not self.allow_insecure_http:
            raise ValueError(
                "KIOSK_API_BASE_URL must use https for non-local servers "
                "(set KIOSK_ALLOW_INSECURE_HTTP=true only for a trusted network)"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    from app.storage.preferences import KioskPreferences

    return KioskPreferences().apply_to(Settings())
