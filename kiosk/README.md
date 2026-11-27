# Attendance Kiosk Application

A standalone desktop kiosk application built with **Python and PySide6** that connects camera devices to a centralized **FastAPI Attendance Management System**.

The kiosk acts as a client application responsible for managing connected cameras, authenticating registered devices, communicating with the backend server, and submitting attendance events.

## 1. Overview

The Attendance Kiosk is designed to run on Ubuntu/Linux computers connected to one or more cameras.

It communicates with the central attendance backend through REST APIs. Face detection and recognition are handled by the backend server, while the kiosk manages camera input and securely transmits the required information.

### Key Responsibilities

- Manage one or multiple connected cameras.
- Capture camera frames.
- Authenticate the kiosk using its registered device credentials.
- Communicate with the FastAPI backend.
- Submit attendance events.
- Send periodic device heartbeat requests.
- Store application preferences locally.
- Securely store device credentials.
- Display application status and operational information.

## 2. Architecture

The application follows a modular architecture that separates camera management, API communication, business logic, storage, and user interface responsibilities.

```text
                    Attendance Kiosk
                   (PySide6 Desktop App)
                            |
             +--------------+--------------+
             |              |              |
          Camera          Services          UI
          Module          Module           Module
             |              |              |
        Camera Manager   API Client     Main Window
        Camera Worker    Device Auth
                         Attendance
                         Heartbeat
                            |
                      Secure Storage
                            |
                            |
                   REST API Communication
                            |
                            v
                 FastAPI Attendance Backend
                            |
                +-----------+-----------+
                |           |           |
             Camera     Face Recognition
             Processing    Engine
                            |
                       Attendance
                       Management
                            |
                            v
                       PostgreSQL
```

### Communication Flow

1. The kiosk starts and loads its local configuration.
2. The application retrieves its stored device credentials.
3. The device authenticates with the FastAPI backend.
4. The camera manager initializes available cameras.
5. Camera workers capture frames.
6. The kiosk communicates with the backend according to the configured API integration.
7. The backend performs face detection and recognition.
8. The backend processes attendance events.
9. The kiosk periodically sends heartbeat requests to report device connectivity and status.

## 3. Project Structure

```text
attendance-kiosk/
│
├── app/
│   ├── application.py
│   ├── config.py
│   │
│   ├── camera/
│   │   ├── camera_manager.py
│   │   ├── camera_worker.py
│   │   └── __init__.py
│   │
│   ├── models/
│   │   ├── api.py
│   │   └── __init__.py
│   │
│   ├── services/
│   │   ├── api_client.py
│   │   ├── attendance.py
│   │   ├── device_auth.py
│   │   ├── heartbeat.py
│   │   └── __init__.py
│   │
│   ├── storage/
│   │   ├── preferences.py
│   │   ├── secure_storage.py
│   │   └── __init__.py
│   │
│   ├── ui/
│   │   ├── main_window.py
│   │   └── __init__.py
│   │
│   └── utils/
│       ├── exceptions.py
│       ├── logger.py
│       └── __init__.py
│
├── docs/
│   └── API_INTEGRATION.md
│
├── scripts/
│   └── store_device_key.py
│
├── tests/
│   ├── test_api_client.py
│   └── test_config.py
│
├── main.py
├── pyproject.toml
├── uv.lock
└── README.md
```

## 4. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application development |
| PySide6 | Desktop graphical interface |
| OpenCV | Camera access and frame capture |
| HTTPX | HTTP communication with backend |
| FastAPI | Central attendance backend |
| Pydantic | API data validation |
| uv | Python dependency management |
| pytest | Automated testing |
| Linux/Ubuntu | Target operating system |

## 5. Requirements

Before installing the application, ensure your system has:

- Ubuntu/Linux operating system.
- Python 3.12 or compatible version.
- `uv` package manager.
- USB webcam or supported camera device.
- Network connectivity to the FastAPI backend.

## 6. Installation

### Step 1: Clone the repository

```bash
git clone <repository-url>
cd attendance-kiosk
```

### Step 2: Install dependencies

```bash
uv sync
```

This creates the virtual environment and installs the dependencies defined in `pyproject.toml` and `uv.lock`.

### Step 3: Configure the application

Review:

```text
app/config.py
```

Configure the backend API URL and other application settings according to your environment.

For example:

```env
API_BASE_URL=http://127.0.0.1:8000
```

Use the actual configuration mechanism implemented in your application.

### Step 4: Configure device credentials

Use the device registration process provided by your backend.

Store the issued device key securely using the provided script:

```bash
uv run python scripts/store_device_key.py
```

Do not commit device keys, tokens, or other credentials to Git.

### Step 5: Start the application

```bash
uv run python main.py
```

## 7. Application Modules

### Camera Module

Location: `app/camera/`

Responsible for camera initialization and frame capture.

- `camera_manager.py`: Manages available cameras and their lifecycle.
- `camera_worker.py`: Handles camera capture operations independently.

### Services Module

Location: `app/services/`

Contains the application's business and communication services.

| File | Responsibility |
|---|---|
| `api_client.py` | Handles HTTP requests to the backend |
| `attendance.py` | Manages attendance-related communication |
| `device_auth.py` | Handles device authentication |
| `heartbeat.py` | Reports device connectivity and status |

### Models Module

Location: `app/models/`

Defines API-related data models and validation structures.

### Storage Module

Location: `app/storage/`

Handles local application data.

- `preferences.py`: Stores application preferences.
- `secure_storage.py`: Handles sensitive device credentials.

### UI Module

Location: `app/ui/`

Contains the PySide6 graphical interface.

- `main_window.py`: Main application window.

### Utils Module

Location: `app/utils/`

Provides shared utilities.

- `exceptions.py`: Custom application exceptions.
- `logger.py`: Application logging configuration.

## 8. Backend Integration

The kiosk communicates with the central FastAPI attendance backend using HTTP APIs.

The backend is responsible for:

- Device registration and authentication.
- Face detection and recognition.
- Employee identification.
- Attendance validation and recording.
- Device management.
- Attendance reporting.

The kiosk is responsible for:

- Camera management.
- Image/frame capture.
- Secure device authentication.
- API communication.
- Attendance request submission.
- Device heartbeat reporting.

For detailed integration information, see:

`docs/API_INTEGRATION.md`

## 9. Running Tests

Run all automated tests:

```bash
uv run pytest
```

Run a specific test:

```bash
uv run pytest tests/test_api_client.py
```

Run tests with verbose output:

```bash
uv run pytest -v
```

## 10. Development Guidelines

Follow these guidelines when extending the application:

- Keep camera operations separate from UI operations.
- Avoid blocking the PySide6 main thread.
- Use background workers for camera capture and long-running network requests.
- Keep backend communication inside the services module.
- Never hardcode device credentials.
- Store sensitive information using secure storage.
- Handle network failures and backend timeouts gracefully.
- Use structured logging for troubleshooting.
- Write automated tests for important services.
- Keep API models synchronized with backend contracts.

## 11. Security Considerations

- Use HTTPS when communicating with production servers.
- Protect device keys and authentication tokens.
- Never expose credentials in application logs.
- Validate backend responses.
- Implement appropriate request timeouts.
- Restrict access to local configuration and credential files.
- Provide a mechanism to revoke compromised device credentials.

## 12. Troubleshooting

| Problem | Possible Solution |
|---|---|
| Camera not detected | Check USB connection and camera permissions |
| Backend unavailable | Verify API URL and network connectivity |
| Authentication failed | Verify device registration and credentials |
| Heartbeat failure | Check backend connectivity |
| Application crashes | Inspect application logs |
| Dependencies missing | Run `uv sync` |

## 13. Future Improvements

Potential enhancements include:

- Multiple camera configuration through the UI.
- Automatic camera reconnection.
- Offline attendance event queue.
- Automatic synchronization after network recovery.
- Device health monitoring.
- Configurable heartbeat intervals.
- Application auto-update mechanism.
- System tray integration.
- Kiosk mode and automatic startup.
- Improved diagnostic and logging interface.

## 14. License

Specify the license applicable to this project.

---

**Attendance Kiosk Application**

A modular desktop client for a centralized, secure, and scalable attendance management system.