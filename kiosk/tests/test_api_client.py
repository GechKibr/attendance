import base64
import json

import httpx
import pytest

from app.models.api import ScanResult
from app.services.api_client import ApiClient
from app.utils.exceptions import ApiError

HEARTBEAT = {"id": 1, "device_id": 2, "received_at": "2026-01-01T00:00:00Z"}


def make_client(handler) -> ApiClient:
    return ApiClient("http://test/", "secret-key", transport=httpx.MockTransport(handler))


def test_heartbeat_sends_device_key_and_parses_response():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["key"] = request.headers["X-Device-Key"]
        seen["path"] = request.url.path
        return httpx.Response(200, json=HEARTBEAT)

    result = make_client(handler).heartbeat({"queued_offline_events": 0})
    assert result.received_at == HEARTBEAT["received_at"]
    assert seen == {"key": "secret-key", "path": "/api/v1/devices/heartbeat"}


def test_scan_payload_and_response():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"result": "success", "employee_id": 5})

    result = make_client(handler).scan([b"abc"], action="check_in", client_event_id="evt-1")
    assert result.result is ScanResult.SUCCESS
    assert seen["body"] == {
        "frames": [base64.b64encode(b"abc").decode()],
        "action": "check_in",
        "client_event_id": "evt-1",
    }


def test_auth_error_hides_backend_detail_and_is_not_retryable():
    def handler(request):
        return httpx.Response(401, json={"detail": "key abc123 is revoked"})

    with pytest.raises(ApiError) as info:
        make_client(handler).heartbeat()
    assert info.value.status_code == 401
    assert info.value.is_auth_error
    assert not info.value.retryable
    assert "abc123" not in str(info.value)


def test_server_error_is_retryable():
    with pytest.raises(ApiError) as info:
        make_client(lambda request: httpx.Response(503)).heartbeat()
    assert info.value.retryable


@pytest.mark.parametrize(
    "error",
    [httpx.ConnectError("x"), httpx.ReadTimeout("x"), httpx.RemoteProtocolError("x")],
)
def test_transport_errors_are_retryable(error):
    def handler(request):
        raise error

    with pytest.raises(ApiError) as info:
        make_client(handler).heartbeat()
    assert info.value.retryable


def test_invalid_json_raises_api_error():
    with pytest.raises(ApiError):
        make_client(lambda request: httpx.Response(200, content=b"not json")).heartbeat()


def test_invalid_scan_response_raises_api_error():
    with pytest.raises(ApiError):
        make_client(lambda request: httpx.Response(200, json={"result": "bogus"})).scan([b"x"])
