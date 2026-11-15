# Backend API integration

This document records the contracts inspected in `backend/app` before kiosk
integration code is written. The backend is mounted under `/api/v1` by
`backend/app/api/v1/router.py`.

| Operation | Actual endpoint | HTTP method | Authentication | Request format | Response |
| --- | --- | --- | --- | --- | --- |
| Device authentication | No standalone endpoint | N/A | `X-Device-Key: <api key>` on a protected request | Header only; the backend hashes the key and loads the device | `401` with `Missing device key` or `Invalid or inactive device` when rejected |
| Device heartbeat | `/api/v1/devices/heartbeat` | `POST` | `X-Device-Key` | JSON: `cpu_percent`, `avg_latency_ms`, `queued_offline_events`, `clock_skew_seconds` | `DeviceHeartbeatOut`: heartbeat id, device id, received time, IP, and metrics |
| Attendance check-in/check-out | `/api/v1/kiosk/scan` | `POST` | `X-Device-Key` | JSON `ScanRequest`: `frames` (1–10 base64 images), optional idempotency keys, optional `action` (`check_in`/`check_out`), optional `occurred_at` | `ScanResponse`: `result`, message, employee id, action, score, scan/event/record ids |

## Provisioning and device lifecycle

`POST /api/v1/devices` creates a device, but it requires a logged-in admin
user with the `device:manage` permission. It returns the generated API key
once in `DeviceCreatedOut`; the database stores only its hash. The kiosk must
receive that one-time key through an administrator-controlled secure transfer.

`GET /api/v1/devices` and `PATCH /api/v1/devices/{device_id}` are also
admin-only. There is no device enrollment endpoint for kiosk self-registration.
Deactivation is performed by updating `active` to `false`; inactive devices are
rejected by the shared `CurrentDevice` dependency.

## Backend behavior and error mapping

The scan endpoint delegates recognition and attendance rules to
`recognition_service.process_scan`; the kiosk must not duplicate those rules or
face recognition. Results include `success`, `no_face`, `low_quality`,
`liveness_failed`, `unknown_face`, `ambiguous_match`, `duplicate`, and
`inactive_employee`, plus `error` as defined in `backend/app/models/enums.py`.

The kiosk should treat `401` as authentication failure, connection/timeouts as
server unavailable, validation responses (`422`) as invalid request/image, and
the scan service's `400` responses as backend-reported attendance failures.
The exact `detail` value should be shown only as a safe user-facing message;
credentials and raw request data must never be logged.
