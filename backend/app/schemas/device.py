from datetime import datetime

from pydantic import Field

from app.schemas.common import InputModel, OutputModel, UpdateModel, optional_text, text

__all__ = [
    "Device",
    "DeviceCreate",
    "DeviceCreatedOut",
    "DeviceHeartbeatOut",
    "DeviceHeartbeatRequest",
    "DeviceOut",
    "DeviceUpdate",
]


class DeviceCreate(InputModel):
    name: text(1, 100)
    location: optional_text(200) = None
    app_version: optional_text(30) = None
    active: bool = True


class DeviceUpdate(UpdateModel):
    non_nullable = frozenset({"name", "active"})
    name: text(1, 100) | None = None
    location: optional_text(200) = None
    app_version: optional_text(30) = None
    active: bool | None = None


class DeviceOut(OutputModel):
    id: int
    name: str
    location: str | None
    app_version: str | None
    active: bool
    last_seen_at: datetime | None
    created_at: datetime
    updated_at: datetime


Device = DeviceOut


class DeviceCreatedOut(OutputModel):
    device: DeviceOut
    api_key: str


class DeviceHeartbeatRequest(InputModel):
    cpu_percent: float | None = Field(None, ge=0, le=100)
    avg_latency_ms: int | None = Field(None, ge=0)
    queued_offline_events: int = Field(0, ge=0)
    clock_skew_seconds: float | None = None


class DeviceHeartbeatOut(OutputModel):
    id: int
    device_id: int
    received_at: datetime
    ip_address: str | None
    cpu_percent: float | None
    avg_latency_ms: int | None
    queued_offline_events: int
    clock_skew_seconds: float | None
