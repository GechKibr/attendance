from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path


class Settings(BaseSettings):
    title: str = "Attendance system API"
    frontend_url: str = "http://localhost:5173"
    allowed_origins: str = "http://localhost:5173"
    database_url: str
    debug:bool=True
    shift_start_time: str = "02:00"
    shift_grace_minutes: int = 15
    minimum_checkout_gap_seconds: int = 600
    max_enrollment_photos: int = 7
    max_photo_bytes: int = 7 * 1024 * 1024
    blur_threshold: float = 40.0
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env"
    )

settings = Settings()



