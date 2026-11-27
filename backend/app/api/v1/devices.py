from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select

from app.core.clock import utcnow
from app.core.deps import CurrentDevice, DbSession, require_permission
from app.core.security import generate_device_api_key, hash_token
from app.models.device import Device
from app.models.device_heartbeat import DeviceHeartbeat
from app.schemas.device import (
    DeviceCreate,
    DeviceCreatedOut,
    DeviceHeartbeatOut,
    DeviceHeartbeatRequest,
    DeviceOut,
    DeviceUpdate,
)

router = APIRouter(prefix="/devices", tags=["devices"])


@router.get("", response_model=list[DeviceOut])
def list_devices(
    db: DbSession, _: object = Depends(require_permission("device", "manage"))
):
    return db.scalars(select(Device).order_by(Device.name)).all()


@router.post("", response_model=DeviceCreatedOut, status_code=status.HTTP_201_CREATED)
def create_device(
    payload: DeviceCreate,
    db: DbSession,
    _: object = Depends(require_permission("device", "manage")),
):
    api_key = generate_device_api_key()
    device = Device(**payload.model_dump(), api_key_hash=hash_token(api_key))
    db.add(device)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Device name already exists."
        ) from exc
    db.refresh(device)
    return {"device": device, "api_key": api_key}


@router.get("/{device_id}", response_model=DeviceOut)
def get_device(
    device_id: int,
    db: DbSession,
    _: object = Depends(require_permission("device", "manage")),
):
    device = db.get(Device, device_id)
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Device not found.")
    return device


@router.patch("/{device_id}", response_model=DeviceOut)
def update_device(
    device_id: int,
    payload: DeviceUpdate,
    db: DbSession,
    _: object = Depends(require_permission("device", "manage")),
):
    device = db.get(Device, device_id)
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Device not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(device, field, value)
    db.commit()
    return device


@router.post("/heartbeat", response_model=DeviceHeartbeatOut)
def heartbeat(
    payload: DeviceHeartbeatRequest,
    request: Request,
    device: CurrentDevice,
    db: DbSession,
):
    row = DeviceHeartbeat(
        device_id=device.id,
        ip_address=request.client.host if request.client else None,
        **payload.model_dump(),
    )
    device.last_seen_at = utcnow()
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device(
    device_id: int,
    db: DbSession,
    _: object = Depends(require_permission("device", "manage")),
):
    """Permanently delete a device.

    Attendance events and scan logs that referenced this device are preserved
    with their device_id set to NULL (the foreign keys use ON DELETE SET NULL).
    Device heartbeats are removed via cascade.

    Returns 204 on success, 404 if the device does not exist.
    """
    device = db.get(Device, device_id)
    if device is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Device not found.")
    try:
        db.delete(device)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Cannot delete this device due to a database constraint. "
            "Deactivate it instead.",
        ) from exc


@router.get("/{device_id}/heartbeats", response_model=list[DeviceHeartbeatOut])
def list_heartbeats(
    device_id: int,
    db: DbSession,
    limit: int = 100,
    _: object = Depends(require_permission("device", "manage")),
):
    if db.get(Device, device_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Device not found.")
    return db.scalars(
        select(DeviceHeartbeat)
        .where(DeviceHeartbeat.device_id == device_id)
        .order_by(DeviceHeartbeat.received_at.desc())
        .limit(min(limit, 500))
    ).all()
