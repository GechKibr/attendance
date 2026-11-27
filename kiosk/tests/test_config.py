import pytest
from pydantic import ValidationError

from app.config import Settings


def make(**kwargs) -> Settings:
    return Settings(_env_file=None, **kwargs)


def test_trailing_slash_is_removed():
    assert make(api_base_url="https://api.example.com/").api_base_url == "https://api.example.com"


@pytest.mark.parametrize("url", ["http://127.0.0.1:8000", "http://localhost:8000"])
def test_plain_http_allowed_for_localhost(url):
    assert make(api_base_url=url).api_base_url == url


def test_plain_http_rejected_for_remote_hosts():
    with pytest.raises(ValidationError):
        make(api_base_url="http://attendance.example.com")


def test_plain_http_override():
    settings = make(api_base_url="http://10.0.0.5:8000", allow_insecure_http=True)
    assert settings.api_base_url == "http://10.0.0.5:8000"


def test_rejects_non_http_scheme_and_empty_url():
    for bad in ("ftp://example.com", "   "):
        with pytest.raises(ValidationError):
            make(api_base_url=bad)


def test_admin_pin_has_no_default():
    assert make().admin_pin == ""


def test_environment_value_is_marked_as_set(monkeypatch):
    monkeypatch.setenv("KIOSK_CAMERA_INDEX", "2")
    settings = Settings(_env_file=None)
    assert settings.camera_index == 2
    assert "camera_index" in settings.model_fields_set
