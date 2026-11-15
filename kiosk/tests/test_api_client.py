import base64

import httpx

from app.services.api_client import ApiClient


def test_heartbeat_and_scan_use_device_auth_and_backend_contract() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/heartbeat"):
            return httpx.Response(
                200,
                json={
                    "id": 4,
                    "device_id": 2,
                    "received_at": "2026-11-14T06:00:00Z",
                },
            )
        return httpx.Response(
            200,
            json={
                "result": "success",
                "message": "Check-in recorded.",
                "employee_id": 9,
                "action": "check_in",
            },
        )

    client = ApiClient("http://localhost:8000", "secret-key")
    client._client = httpx.Client(transport=httpx.MockTransport(handler))

    heartbeat = client.heartbeat()
    scan = client.scan(
        [b"jpeg-1", b"jpeg-2", b"jpeg-3"],
        action="check_in",
        client_event_id="event-123",
    )

    assert heartbeat.device_id == 2
    assert scan.employee_id == 9
    assert requests[0].headers["X-Device-Key"] == "secret-key"
    payload = httpx.Request(
        "POST", "http://localhost", content=requests[1].content
    ).read()
    encoded_payload = payload.decode()
    assert base64.b64encode(b"jpeg-1").decode("ascii") in encoded_payload
    assert base64.b64encode(b"jpeg-2").decode("ascii") in encoded_payload
    assert base64.b64encode(b"jpeg-3").decode("ascii") in encoded_payload
    assert encoded_payload.count('"frames"') == 1
    assert '"action":"check_in"' in payload.decode()

    client.close()
