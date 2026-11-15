import base64
import logging
from collections.abc import Mapping, Sequence

import httpx

from app.models.api import HeartbeatResponse, ScanResponse
from app.utils.exceptions import ApiError

logger = logging.getLogger(__name__)


class ApiClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        request_timeout: float = 10.0,
        upload_timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.request_timeout = request_timeout
        self.upload_timeout = upload_timeout
        self._client = httpx.Client()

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
    ) -> ScanResponse:
        payload: dict[str, object] = {
            "frames": [base64.b64encode(frame).decode("ascii") for frame in frames]
        }
        if action:
            payload["action"] = action
        if client_event_id:
            payload["client_event_id"] = client_event_id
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
            detail = "Backend request failed."
            try:
                body = exc.response.json()
                if isinstance(body, dict) and isinstance(body.get("detail"), str):
                    detail = body["detail"]
            except ValueError:
                pass
            raise ApiError(detail, exc.response.status_code) from exc
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise ApiError("Backend is unavailable.") from exc
        except ValueError as exc:
            raise ApiError("Backend returned invalid JSON.") from exc
