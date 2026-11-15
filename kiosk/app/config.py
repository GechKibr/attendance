from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Non-secret kiosk configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="KIOSK_",
        extra="ignore",
        case_sensitive=False,
    )

    organization_name: str = "Attendance"
    api_base_url: str = "http://127.0.0.1:8000"
    device_id: str = ""
    camera_index: int = Field(default=0, ge=0)
    camera_width: int = Field(default=1280, ge=320)
    camera_height: int = Field(default=720, ge=240)
    heartbeat_interval_seconds: int = Field(default=30, ge=5)
    request_timeout_seconds: float = Field(default=10.0, gt=0)
    upload_timeout_seconds: float = Field(default=30.0, gt=0)
    fullscreen: bool = True
    config_directory: Path = Path("~/.config/attendance-kiosk").expanduser()

    @field_validator("api_base_url")
    @classmethod
    def normalize_api_base_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        if not value:
            raise ValueError("KIOSK_API_BASE_URL must not be empty")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
