class KioskError(Exception):
    """Base class for expected kiosk failures."""


class DeviceCredentialError(KioskError):
    """Raised when the device API key is missing or cannot be stored."""


class ApiError(KioskError):
    """Raised for an unsuccessful backend request.

    ``retryable`` is True for failures that are likely transient (network
    problems, timeouts, 5xx, 429) and therefore safe to queue and retry with
    the same ``client_event_id``.
    """

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        *,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable

    @property
    def is_auth_error(self) -> bool:
        return self.status_code in (401, 403)


class CameraError(KioskError):
    """Raised when the camera cannot be opened or read."""
