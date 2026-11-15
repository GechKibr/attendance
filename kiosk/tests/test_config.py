from app.config import Settings


def test_settings_normalize_api_base_url() -> None:
    settings = Settings(api_base_url="http://localhost:8000///")

    assert settings.api_base_url == "http://localhost:8000"


def test_settings_reject_empty_api_base_url() -> None:
    try:
        Settings(api_base_url="   ")
    except ValueError as exc:
        assert "must not be empty" in str(exc)
    else:
        raise AssertionError("Expected empty API base URL to be rejected")
