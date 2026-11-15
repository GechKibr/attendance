class KioskError(Exception):
    """Base class for expected kiosk failures."""


class DeviceCredentialError(KioskError):
    """Raised when the device API key is missing or cannot be stored."""


class ApiError(KioskError):
    """Raised for an unsuccessful backend request."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class CameraError(KioskError):
    """Raised when the camera cannot be opened or read."""
