# Project: Build a PySide6 Attendance Kiosk Application

## 1. Role and Objective

Act as a senior Python desktop application developer and software architect specializing in:

- Python
- PySide6 / Qt
- FastAPI REST API integration
- OpenCV
- HTTPX
- PostgreSQL-backed applications
- Linux / Ubuntu application deployment
- Secure device authentication

Your task is to build a separate, professional Attendance Kiosk desktop application using PySide6.

The application must integrate with my existing FastAPI Attendance Management System.

**Important architectural decision: Face recognition happens on the FastAPI server, NOT inside the kiosk application.**

The kiosk captures images from a USB webcam and sends them to the backend. The backend authenticates the device, performs face recognition, processes attendance rules, saves attendance records, and returns the result.

## Current implementation

The kiosk now includes the Milestones 1–5 foundation:

- PySide6 fullscreen window with live date/time and service status.
- OpenCV camera capture in a dedicated Qt worker thread.
- JPEG frame capture without local face recognition.
- Secure device API-key storage through Ubuntu Secret Service/keyring.
- Authenticated heartbeat requests to `POST /api/v1/devices/heartbeat`.
- Attendance requests to `POST /api/v1/kiosk/scan` using the backend's base64 JSON contract.
- Check-in/check-out buttons, duplicate-click protection, backend result display, and clean shutdown.

### Local run

From this directory:

```bash
cp .env.example .env
# Set KIOSK_DEVICE_ID to the device name registered in the admin dashboard.
uv run python scripts/store_device_key.py DEV-001
uv run python main.py
```

For local-only testing, `KIOSK_DEVICE_API_KEY` may be set in the environment,
but production deployments should use `store_device_key.py`. The key is never
written to the kiosk configuration file or application logs.

Start the backend separately:

```bash
cd ../backend
uv run python main.py
```

The backend must be running at the configured `KIOSK_API_BASE_URL`, and the
registered device must be active. On Ubuntu, the kiosk user must have access to
the webcam device (usually through the `video` group):

```bash
sudo usermod -aG video "$USER"
```

Log out and back in after changing group membership. The verified backend
contracts and response mappings are documented in `docs/API_INTEGRATION.md`.

---

# 2. Existing System Architecture

My existing system contains:

### Backend

- FastAPI
- Python
- SQLAlchemy 2.0
- PostgreSQL
- OpenCV
- YuNet face detector
- SFace face recognizer
- ONNX models
- Device authentication and management
- Attendance check-in/check-out endpoints
- Device heartbeat functionality

### Frontend

- React
- TypeScript
- Vite
- Admin dashboard
- Device Management tab

### Kiosk Application (New)

- PySide6
- Python
- OpenCV for camera capture only
- HTTPX for backend communication
- Ubuntu Linux

The kiosk must be an independent desktop application. Do not merge it into the React frontend or FastAPI backend.

---

# 3. CRITICAL: Investigate the Existing Backend First

Before implementing anything, inspect the existing backend source code.

Locate and investigate:

1. Device SQLAlchemy models.
2. Device Pydantic schemas.
3. Device API routers.
4. Device registration and authentication.
5. Device API key generation and validation.
6. Device heartbeat endpoints.
7. Device activation/deactivation.
8. Attendance check-in endpoint.
9. Attendance check-out endpoint.
10. Image upload requirements.
11. Authentication dependencies.
12. Device-to-attendance record relationships.
13. Error response formats.
14. Existing API prefixes and route registration.

Inspect the actual source code instead of assuming endpoint names.

Create an API integration document that identifies:

| Operation             | Actual endpoint | HTTP method | Authentication | Request format | Response |
| --------------------- | --------------- | ----------- | -------------- | -------------- | -------- |
| Device authentication | Inspect backend |             |                |                |          |
| Device heartbeat      | Inspect backend |             |                |                |          |
| Attendance check-in   | Inspect backend |             |                |                |          |
| Attendance check-out  | Inspect backend |             |                |                |          |

If the backend does not contain a required endpoint, report it. Do not invent a replacement endpoint.

Preserve the existing backend business logic.

---

# 4. Application Architecture

Build the kiosk using a modular architecture.

Recommended project structure:

kiosk/
│
├── app/
│   ├── main.py
│   ├── application.py
│   ├── config.py
│   │
│   ├── camera/
│   │   ├── camera_manager.py
│   │   └── camera_worker.py
│   │
│   ├── services/
│   │   ├── api_client.py
│   │   ├── device_auth.py
│   │   ├── heartbeat.py
│   │   ├── attendance.py
│   │   └── connection_monitor.py
│   │
│   ├── models/
│   │   ├── device.py
│   │   └── attendance.py
│   │
│   ├── ui/
│   │   ├── main_window\.py
│   │   ├── home_page.py
│   │   ├── camera_view\.py
│   │   ├── attendance_result.py
│   │   ├── settings_page.py
│   │   └── components/
│   │
│   ├── storage/
│   │   └── secure_storage.py
│   │
│   └── utils/
│       ├── logger.py
│       └── exceptions.py
│
├── tests/
│
├── scripts/
│
├── .env.example
├── .gitignore
├── pyproject.toml
└── README.md

You may improve this structure if there is a good architectural reason, but maintain separation of concerns.

---

# 5. Functional Requirements

## A. First-Time Device Configuration

The kiosk must support first-time device provisioning.

The configuration should include:

- FastAPI server base URL.
- Device identifier.
- Device API key.
- Camera device selection.
- Camera resolution.
- Application configuration.

The device ID and API key must correspond to a device registered through my existing Admin Dashboard.

Provide a simple setup screen where an authorized administrator can configure the kiosk.

If the backend generates the API key during device registration, support securely transferring that credential to the kiosk.

Security requirements:

- Never hardcode API keys.
- Never put device credentials in frontend code.
- Never log API keys.
- Never expose stored API key hashes.
- Store secrets in Ubuntu's Secret Service/keyring where available.
- Use secure permissions for local configuration.
- Never send credentials to an untrusted server.
- Support credential replacement and device revocation.

Do not invent a device enrollment API if the backend does not provide one.

## B. Device Authentication

Implement device authentication according to the existing FastAPI authentication dependency.

Requirements:

1. Load device credentials securely.
2. Connect to the configured API server.
3. Send the correct authentication header.
4. Handle invalid credentials.
5. Handle inactive devices.
6. Handle server unavailable errors.
7. Handle expired or revoked credentials.
8. Display device authentication status.

The backend must identify the device from its authenticated credentials.

Do not trust a device ID supplied by the client as proof of identity.

## C. Camera Management

Use OpenCV only for camera capture.

Requirements:

- Detect available USB cameras.
- Allow camera selection.
- Display live webcam preview.
- Support configurable resolution.
- Start and stop camera capture.
- Handle camera disconnection.
- Handle camera reconnection.
- Release camera resources correctly.
- Avoid blocking the Qt main thread.
- Use QThread and Qt signals for background camera processing.

Initially support one USB camera per kiosk.

Design the camera manager so additional cameras can be supported later.

Do not perform face recognition locally.

## D. Attendance Processing

Implement the following workflow:

1. Employee approaches the kiosk.
2. Kiosk displays the camera preview.
3. Employee initiates attendance capture.
4. Kiosk captures an image.
5. Kiosk sends the image to the existing FastAPI attendance endpoint.
6. Backend authenticates the kiosk device.
7. Backend performs face detection and recognition.
8. Backend applies attendance rules.
9. Backend records attendance in PostgreSQL.
10. Backend returns the attendance response.
11. Kiosk displays the result.

Display appropriate outcomes:

- Successful check-in.
- Successful check-out.
- Employee not recognized.
- Face detection failed.
- Multiple faces detected.
- Employee already checked in.
- Attendance already completed.
- Device authentication failed.
- Server unavailable.
- Invalid image.

Use the actual response structures returned by the backend.

Do not implement duplicate attendance rules inside the kiosk.

The backend is the source of truth.

## E. Device Heartbeat

Implement periodic device heartbeat communication.

Requirements:

- Use the existing heartbeat endpoint.
- Send heartbeat at a configurable interval.
- Display connection status.
- Display the last successful heartbeat.
- Handle temporary network failures.
- Retry using bounded exponential backoff.
- Avoid overlapping heartbeat requests.
- Stop background tasks cleanly when the application closes.

Do not allow the kiosk to report itself as online without a successful backend response.

## F. Network and API Client

Use HTTPX.

Build a reusable asynchronous or background-thread API client.

Requirements:

- Centralized base URL configuration.
- Authentication header management.
- Request timeout.
- Proper HTTP status handling.
- Connection error handling.
- JSON response validation.
- Multipart image upload.
- Structured application exceptions.
- Safe logging.

Do not perform long-running network operations on the Qt main thread.

Avoid duplicate submissions when the employee clicks repeatedly.

Use an appropriate request timeout for image uploads.

---

# 6. User Interface Design

Build a clean, professional attendance kiosk interface.

The main screen should contain:

### Header

- Organization name.
- Device name.
- Device connection indicator.
- Current date and time.

### Main area

- Large webcam preview.
- Attendance instructions.
- Capture/attendance action.

### Result area

- Employee name when returned by the backend.
- Attendance operation.
- Check-in/check-out result.
- Timestamp.
- Success or failure message.

### Settings

Provide an administrator-protected settings page for:

- API server URL.
- Device information.
- Camera selection.
- Camera resolution.
- Connection testing.
- Device authentication status.

### UI Requirements

- Full-screen kiosk mode.
- Responsive layout.
- Clear status messages.
- Professional typography.
- Loading indicators.
- Error messages.
- Success notifications.
- Appropriate Qt signals and slots.
- No blocking UI operations.

Do not expose administrative device credentials to ordinary employees.

---

# 7. One-PC Development and Testing

Initially, I have only one Ubuntu PC.

I want to test the entire system locally.

The setup should support:

- FastAPI backend on localhost.
- PostgreSQL database.
- React admin dashboard.
- One registered device: DEV-001.
- One PySide6 kiosk instance.
- One USB webcam.

Example local architecture:

FastAPI: [http://127.0.0.1:8000](http://127.0.0.1:8000)
React: [http://127.0.0.1:5173](http://127.0.0.1:5173)
PostgreSQL: localhost:5432
Kiosk: Local PySide6 application

The kiosk should use the actual device credentials generated by the existing backend.

Use one kiosk instance initially, but keep configuration flexible for multiple devices in the future.

Do not require multiple computers for development.

---

# 8. Technology and Dependencies

Use:

- Python 3.12 or a version compatible with my existing environment.
- PySide6.
- OpenCV.
- HTTPX.
- Pydantic Settings.
- Keyring for secure credential storage.
- pytest.
- pytest-qt where useful.
- uv for dependency management.

Use type hints.

Follow PEP 8.

Use clear class and function names.

Use dependency injection where it improves testability.

Avoid unnecessary dependencies.

---

# 9. Reliability and Security

Implement:

- Graceful application shutdown.
- Camera resource cleanup.
- HTTP connection cleanup.
- Safe exception handling.
- Structured logging.
- Secure credential storage.
- Device authentication.
- Request timeouts.
- Bounded retries.
- Duplicate submission protection.
- Input validation.
- Configuration validation.

Do not store biometric embeddings on the kiosk.

Do not persist captured employee images unnecessarily.

Do not introduce offline attendance storage unless the backend has a properly designed idempotent synchronization mechanism.

Do not disable TLS certificate verification in production.

---

# 10. Testing Strategy

Write tests for:

1. Configuration loading.
2. Device credential loading.
3. Device authentication.
4. API client.
5. Heartbeat service.
6. Camera manager.
7. Attendance request formatting.
8. Backend error handling.
9. Application startup.
10. Application shutdown.

Use mocked HTTP responses for unit tests.

For integration tests, connect to the actual FastAPI backend.

Test the complete workflow:

- Start backend.
- Register DEV-001.
- Configure kiosk.
- Authenticate device.
- Start camera.
- Capture image.
- Submit attendance.
- Receive result.
- Verify PostgreSQL attendance record.
- Verify heartbeat in the admin dashboard.

Do not claim a test passed unless it was actually executed.

---

# 11. Deployment on Ubuntu

Prepare deployment instructions for:

- Installing dependencies.
- Installing camera permissions.
- Running the application.
- Securely configuring device credentials.
- Creating a desktop launcher.
- Configuring automatic startup.
- Running in full-screen kiosk mode.
- Packaging the application.

Start with development execution using uv.

After the application works, prepare a distributable Linux package.

---

# 12. Development Workflow: Implement Incrementally

Do not generate the entire project in one enormous response.

Work through these milestones:

### Milestone 1: Project Foundation

- Inspect backend.
- Create project structure.
- Configure dependencies.
- Create application entry point.
- Open PySide6 main window.

### Milestone 2: Camera

- Detect webcam.
- Capture frames.
- Display live preview.
- Handle camera errors.

### Milestone 3: Device Provisioning and Authentication

- Configure API URL.
- Load device ID and credentials.
- Authenticate against existing backend.
- Display device status.

### Milestone 4: Heartbeat

- Implement background heartbeat.
- Monitor connection.
- Update status indicators.

### Milestone 5: Attendance Integration

- Capture image.
- Send multipart request.
- Receive backend response.
- Display attendance result.

### Milestone 6: Reliability and Testing

- Add error handling.
- Add tests.
- Handle application shutdown.
- Test complete workflow.

### Milestone 7: Ubuntu Deployment

- Package application.
- Configure auto-start.
- Prepare production instructions.

For each milestone:

1. Explain what you are implementing.
2. Identify files to create or modify.
3. Write complete implementation code.
4. Explain important design decisions.
5. Run relevant tests.
6. Fix errors before proceeding.
7. Summarize completed work.

Do not skip milestones.

---

# 13. Strict Rules

- Inspect my existing backend before integration.
- Do not invent API endpoints.
- Do not change existing backend architecture unnecessarily.
- Do not duplicate face recognition logic.
- Do not duplicate attendance business rules.
- Do not assume database model fields.
- Do not assume API request/response structures.
- Do not use mock data in production code.
- Do not hardcode credentials.
- Do not create unnecessary services.
- Keep the application modular and maintainable.
- Make the application usable on Ubuntu with a normal USB webcam.
- Keep future multi-device deployment in mind.

## Final Goal

Deliver a working PySide6 desktop attendance kiosk that runs on Ubuntu, authenticates as a registered device, captures images using a USB camera, communicates with my existing FastAPI backend, receives attendance results, and reports device heartbeat.

**Start with Milestone 1 and backend investigation. Do not begin inventing API integration code until the actual backend contracts have been inspected.**
