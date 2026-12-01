import base64
import logging
from collections.abc import Mapping, Sequence

import httpx

from app.models.api import HeartbeatResponse, ScanResponse
from app.utils.exceptions import ApiError

logger = logging.getLogger(__name__)

_RETRYABLE_STATUS = {408, 425, 429}
_STATUS_MESSAGES = {
    400: "The server rejected the request.",
    401: "This device is not authorized. Contact an administrator.",
    403: "This device is not authorized. Contact an administrator.",
    404: "Server endpoint not found. Check the server address.",
    408: "The server timed out. Please try again.",
    413: "The captured images were too large.",
    422: "The server could not process the request.",
    429: "Too many requests. Please wait a moment.",
}


def _friendly_message(status: int) -> str:
    if status in _STATUS_MESSAGES:
        return _STATUS_MESSAGES[status]
    if status >= 500:
        return "The server had a problem. Please try again shortly."
    return "Backend request failed."


class ApiClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        request_timeout: float = 10.0,
        upload_timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.request_timeout = request_timeout
        self.upload_timeout = upload_timeout
        self._client = httpx.Client(transport=transport)  # thread-safe

    def close(self) -> None:
        self._client.close()

    def heartbeat(self, metrics: Mapping[str, object] | None = None) -> HeartbeatResponse:
        response = self._request(
            "POST",
            "/api/v1/devices/heartbeat",
            json=dict(metrics or {}),
            timeout=self.request_timeout,
        )
        try:
            return HeartbeatResponse.model_validate(response)
        except ValueError as exc:
            raise ApiError("Backend returned an invalid heartbeat response.") from exc

    def scan(
        self,
        frames: Sequence[bytes],
        *,
        action: str | None = None,
        client_event_id: str | None = None,
        session_type: str | None = None,
    ) -> ScanResponse:
        payload: dict[str, object] = {
            "frames": [base64.b64encode(frame).decode("ascii") for frame in frames]
        }
        if action:
            payload["action"] = action
        if client_event_id:
            payload["client_event_id"] = client_event_id
        if session_type:
            payload["session_type"] = session_type
        response = self._request(
            "POST",
            "/api/v1/kiosk/scan",
            json=payload,
            timeout=self.upload_timeout,
        )
        try:
            return ScanResponse.model_validate(response)
        except ValueError as exc:
            raise ApiError("Backend returned an invalid attendance response.") from exc

    def _request(
        self,
        method: str,
        path: str,
        *,
        timeout: float,
        json: Mapping[str, object],
    ) -> object:
        try:
            response = self._client.request(
                method,
                f"{self.base_url}{path}",
                headers={"X-Device-Key": self.api_key},
                json=json,
                timeout=timeout,
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            # The backend's raw "detail" is logged at debug level only; users
            # see a friendly message instead of server internals.
            logger.warning("Backend returned HTTP %s for %s %s", status, method, path)
            logger.debug("Backend error body: %.200s", exc.response.text)
            raise ApiError(
                _friendly_message(status),
                status,
                retryable=status in _RETRYABLE_STATUS or status >= 500,
            ) from exc
        except httpx.TransportError as exc:
            # Timeouts, connection/DNS errors, protocol and proxy failures.
            logger.warning("Backend unreachable (%s) for %s", type(exc).__name__, path)
            raise ApiError("Backend is unavailable.", retryable=True) from exc
        except httpx.InvalidURL as exc:
            raise ApiError("The server address is invalid.") from exc
        except ValueError as exc:
            raise ApiError("Backend returned invalid JSON.") from exc
