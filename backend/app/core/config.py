"""Application settings, loaded from environment variables / backend/.env (pydantic-settings).

Recognition thresholds (match threshold, margin, cooldown, retention...) are NOT here:
they live in the `system_settings` table so an admin can change them without redeploying.
"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]  # backend/


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- app ---
    app_name: str = "M-Attendance Management System"
    environment: Literal["development", "testing", "production"] = "development"
    api_v1_prefix: str = "/api/v1"
    secret_key: str = Field(min_length=32)  # signs/hashes tokens and device keys
    # "a,b" or '["a","b"]' are both accepted
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]
    trust_proxy_headers: bool = (
        False  # True only behind your own reverse proxy (X-Forwarded-For)
    )
    timezone: str = "UTC"  # organization time zone, e.g. Africa/Addis_Ababa

    # --- database ---
    database_url: str  # postgresql+psycopg://user:pass@host:5432/db
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_echo: bool = False

    # --- auth ---
    access_token_expire_minutes: int = Field(60, gt=0)
    max_failed_logins: int = Field(5, gt=0)
    lockout_minutes: int = Field(15, gt=0)
    session_touch_seconds: int = Field(
        60, ge=0
    )  # how often last_used_at / last_seen_at is written

    # --- face recognition (OpenCV YuNet detector + SFace recognizer) ---
    ml_model_dir: Path = BASE_DIR / "app" / "ml_models"
    face_detector_model: str = "face_detection_yunet_2023mar.onnx"
    face_recognizer_model: str = "face_recognition_sface_2021dec.onnx"
    face_model_name: str = (
        "sface"  # stored with every template; change => re-enroll everyone
    )
    face_model_version: str = "2021dec"
    blur_threshold: float = (
        60.0  # Laplacian variance of the face crop; keep your tuned value
    )

    # --- storage ---
    storage_dir: Path = BASE_DIR / "storage"

    # ---------------------------------------------------------------- validators
    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v):
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("["):
                import json

                return json.loads(v)
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @field_validator("timezone")
    @classmethod
    def _valid_timezone(cls, v: str) -> str:
        ZoneInfo(v)  # raises if unknown (on Windows: `uv add tzdata`)
        return v

    @model_validator(mode="after")
    def _production_checks(self):
        if self.environment == "production":
            if self.secret_key.lower().startswith(("replace", "change", "secret")):
                raise ValueError(
                    "SECRET_KEY must be changed from the example value in production"
                )
            if "*" in self.cors_origins:
                raise ValueError("CORS_ORIGINS must not contain '*' in production")
        return self

    # ---------------------------------------------------------------- helpers
    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def tzinfo(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    def model_path(self, filename: str) -> Path:
        return self.ml_model_dir / filename


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
