from fastapi import APIRouter, Depends, HTTPException, status

from app.api.v1.common import service_errors
from app.core.deps import CurrentUser, DbSession, require_permission
from app.models.system_setting import SystemSetting
from app.schemas.settings import SettingDescriptionOut, SettingOut, SettingUpdate
from app.services import settings_service

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=list[SettingDescriptionOut])
def list_settings(
    db: DbSession, _: object = Depends(require_permission("settings", "read"))
):
    return settings_service.describe(db)


@router.get("/{key}", response_model=SettingDescriptionOut)
def get_setting(
    key: str, db: DbSession, _: object = Depends(require_permission("settings", "read"))
):
    for row in settings_service.describe(db):
        if row["key"] == key:
            return row
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Setting not found.")


@router.put("/{key}", response_model=SettingOut)
@service_errors
def set_setting(
    key: str,
    payload: SettingUpdate,
    user: CurrentUser,
    db: DbSession,
    _: object = Depends(require_permission("settings", "manage")),
):
    value = settings_service.set_value(db, key, payload.value, user.id)
    row = db.get(SystemSetting, key)
    return row or {
        "key": key,
        "value": value,
        "description": None,
        "updated_by": user.id,
    }
