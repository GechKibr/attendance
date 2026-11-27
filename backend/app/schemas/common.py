"""Shared building blocks for every schema module.

Conventions
  * *Create / *Update / *Review / *Query / *Request  -> INPUT models: extra fields are rejected (typos
    become 422 errors), text is stripped, and the rules of the database and the services are checked here.
  * *Out  -> OUTPUT models: built from ORM objects (from_attributes). They never contain secrets
    (password_hash, token_hash, api_key_hash, pin_hash, face embeddings) - tests enforce this.
  * *Update models are PARTIAL: only the fields sent are changed. At least one field is required and
    fields that are NOT NULL in the database cannot be set to null.
Rules that need the database (uniqueness, existence of foreign keys, balances, overlaps) stay in the
services; the schemas only check what can be decided from the request itself.
"""

import base64
import binascii
import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Annotated, ClassVar

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    computed_field,
    model_validator,
)

from app.core.clock import utcnow
from app.core.config import settings
from app.core.security import validate_password_strength

INT_MAX = 2_147_483_647  # PostgreSQL INTEGER
MAX_IMAGE_BYTES = 8 * 1024 * 1024  # = services.face_recognition.MAX_IMAGE_BYTES
MAX_SCAN_FRAMES = 10  # = services.recognition_service.MAX_FRAMES
MAX_ENROLL_FRAMES = 30
SCAN_MAX_PAST = timedelta(days=7)  # = recognition_service.MAX_PAST
SCAN_MAX_FUTURE = timedelta(minutes=2)  # = recognition_service.MAX_FUTURE
FUTURE_TOLERANCE = timedelta(minutes=5)  # clock skew allowed for manually entered times
MAX_REPORT_RANGE_DAYS = 366
MAX_LOG_RANGE_DAYS = 90
MAX_PASSWORD_LENGTH = 128
MIN_DATE = date(1950, 1, 1)
MAX_DATE = date(2100, 12, 31)


# ------------------------------------------------------------------ base classes
class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class UpdateModel(InputModel):
    """Partial update. Subclasses list NOT NULL columns in `non_nullable`."""

    non_nullable: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def _at_least_one_field(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        for name in self.non_nullable & self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null.")
        return self


class OutputModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Message(OutputModel):
    detail: str


# ------------------------------------------------------------------ scalar types
Id = Annotated[int, Field(gt=0, le=INT_MAX)]


def _unique(values: list) -> list:
    if len(set(values)) != len(values):
        raise ValueError("Duplicate values are not allowed.")
    return values


IdList = Annotated[list[Id], Field(max_length=500), AfterValidator(_unique)]


def _blank_to_none(v):
    return None if isinstance(v, str) and not v.strip() else v


def text(min_length: int = 1, max_length: int = 100, pattern: str | None = None):
    return Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=min_length,
            max_length=max_length,
            pattern=pattern,
        ),
    ]


def optional_text(max_length: int, pattern: str | None = None):
    """Optional text; an empty string is stored as NULL."""
    return Annotated[
        text(1, max_length, pattern) | None, BeforeValidator(_blank_to_none)
    ]


Name100 = text(1, 100)
Reason1000 = text(3, 1000)  # reasons for corrections / manual punches
Note500 = text(3, 500)  # decision notes (required on rejection)
IdempotencyKey = text(
    8, 64, r"^[A-Za-z0-9_-]+$"
)  # request_id / client_event_id (UUIDs fit)


def _person_name(v: str) -> str:
    for ch in v:
        if not (
            ch.isalpha() or unicodedata.category(ch).startswith("M") or ch in " .'’-"
        ):
            raise ValueError(
                "Names may contain letters, spaces, apostrophes, hyphens and dots only."
            )
    if not any(ch.isalpha() for ch in v):
        raise ValueError("Name must contain letters.")
    return re.sub(r"\s+", " ", v)


PersonName = Annotated[text(1, 100), AfterValidator(_person_name)]


def _phone(v: str) -> str:
    if not re.fullmatch(r"\+?[0-9][0-9 ()\-]*", v):
        raise ValueError("Phone may contain digits, spaces, ( ) - and a leading +.")
    if not 10 <= sum(c.isdigit() for c in v) <= 13:
        raise ValueError("Phone must have 10 to 13 digits.")
    return v


Phone = Annotated[text(10, 20), AfterValidator(_phone)]


def _strong_password(v: SecretStr) -> SecretStr:
    raw = v.get_secret_value()
    if len(raw) > MAX_PASSWORD_LENGTH:
        raise ValueError(
            f"Password cannot be longer than {MAX_PASSWORD_LENGTH} characters."
        )
    validate_password_strength(raw)  # same rule as core.security (raises ValueError)
    return v


NewPassword = Annotated[SecretStr, AfterValidator(_strong_password)]
LoginPassword = Annotated[
    SecretStr, Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)
]


# ------------------------------------------------------------------ date / time helpers
def today_local() -> date:
    return datetime.now(settings.tzinfo).date()


def check_date_range(
    start: date | None,
    end: date | None,
    max_days: int | None = None,
    what: str = "Date range",
):
    if start is not None and end is not None:
        if start > end:
            raise ValueError(f"{what}: the start date is after the end date.")
        if max_days is not None and (end - start).days > max_days:
            raise ValueError(f"{what} cannot be longer than {max_days} days.")


def check_datetime_range(
    start: datetime | None, end: datetime | None, max_days: int | None = None
):
    if start is not None and end is not None:
        if start >= end:
            raise ValueError("The start time must be before the end time.")
        if max_days is not None and (end - start) > timedelta(days=max_days):
            raise ValueError(f"The time range cannot be longer than {max_days} days.")


def not_in_future(value: datetime, tolerance: timedelta = FUTURE_TOLERANCE) -> datetime:
    if value > utcnow() + tolerance:
        raise ValueError("The time cannot be in the future.")
    return value


# ------------------------------------------------------------------ pagination
class PageParams(InputModel):
    page: int = Field(1, ge=1, le=100_000)
    size: int = Field(50, ge=1, le=200)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.size


class Page[T](OutputModel):
    items: list[T]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    size: int = Field(ge=1)

    @computed_field
    @property
    def pages(self) -> int:
        return -(-self.total // self.size)

    @classmethod
    def build(cls, items: list[T], total: int, params: PageParams) -> "Page[T]":
        return cls(items=items, total=total, page=params.page, size=params.size)


# ------------------------------------------------------------------ images (kiosk frames, enrollment photos)
def validate_image_bytes(data: bytes) -> bytes:
    """Size + magic-byte check (JPEG, PNG or WebP). Use it on UploadFile contents too."""
    if not data:
        raise ValueError("Image is empty.")
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("Image is larger than 8 MB.")
    is_jpeg = data.startswith(b"\xff\xd8\xff")
    is_png = data.startswith(b"\x89PNG\r\n\x1a\n")
    is_webp = data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if not (is_jpeg or is_png or is_webp):
        raise ValueError("Image must be a JPEG, PNG or WebP file.")
    return data


def decode_base64_image(value) -> bytes:
    """Accepts base64 text or a data URL ('data:image/jpeg;base64,...'); returns the raw, validated bytes."""
    if isinstance(value, (bytes, bytearray)):
        return validate_image_bytes(bytes(value))
    if not isinstance(value, str):
        raise TypeError("Image must be a base64 string.")
    s = value.strip()
    if s.startswith("data:"):
        header, _, s = s.partition(",")
        if ";base64" not in header:
            raise ValueError("Data URL must be base64 encoded.")
    s = re.sub(r"\s+", "", s)
    if len(s) > MAX_IMAGE_BYTES * 4 // 3 + 16:
        raise ValueError("Image is larger than 8 MB.")
    try:
        raw = base64.b64decode(s, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("Image is not valid base64.")
    return validate_image_bytes(raw)


Base64Image = Annotated[bytes, BeforeValidator(decode_base64_image)]
