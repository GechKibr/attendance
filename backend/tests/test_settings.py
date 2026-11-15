import pytest

from app.models.system_setting import SystemSetting
from app.services import settings_service
from scripts.seed_settings import seed_settings


def test_empty_table_does_not_return_application_defaults(db):
    assert settings_service.get_all(db, force=True) == {}
    assert settings_service.describe(db) == []
    with pytest.raises(settings_service.SettingError, match="not initialized"):
        settings_service.get(db, "scan.cooldown_seconds")


def test_setting_update_is_persisted_and_returned_from_database(db):
    key = "scan.cooldown_seconds"

    settings_service.set_value(db, key, 45)
    settings_service.clear_cache()

    row = db.get(SystemSetting, key)
    assert row is not None
    assert row.value == 45
    assert settings_service.get_all(db, force=True) == {key: 45}
    assert settings_service.describe(db)[0]["value"] == 45

    settings_service.set_value(db, key, 90)
    settings_service.clear_cache()

    assert db.get(SystemSetting, key).value == 90
    assert settings_service.get_all(db, force=True) == {key: 90}


def test_seed_settings_is_idempotent_and_preserves_existing_values(db):
    created, existing = seed_settings(db)
    assert created == len(settings_service.DEFAULT_SETTINGS)
    assert existing == 0

    row = db.get(SystemSetting, "scan.cooldown_seconds")
    row.value = 15
    db.flush()

    created, existing = seed_settings(db)
    assert created == 0
    assert existing == len(settings_service.DEFAULT_SETTINGS)
    assert db.get(SystemSetting, "scan.cooldown_seconds").value == 15
