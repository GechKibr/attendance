# Face Recognition Attendance System

Attendance system for organizations with hundreds of employees. Employees check in and out by looking at a camera. The backend detects the face, creates an embedding with OpenCV's SFace model (after YuNet face detection), and matches it against enrolled faces using cosine similarity.

| Layer            | Technology                                                                      |
| ---------------- | ------------------------------------------------------------------------------- |
| Frontend         | React (Vite + TypeScript)                                                       |
| Backend          | FastAPI (Python 3.12+), managed with **uv**                                     |
| Database         | PostgreSQL 15+                                                                  |
| Computer vision  | OpenCV: YuNet face detector + SFace face recognizer (ONNX models, run by `cv2`) |
| ORM / migrations | SQLAlchemy 2.0 + Alembic                                                        |

---

## Table of contents

1. [Features](#features)
2. [How it works](#how-it-works)
3. [Project status](#project-status)
4. [Folder structure](#folder-structure)
5. [Prerequisites](#prerequisites)
6. [Quick start](#quick-start)
7. [Backend setup (FastAPI + uv)](#backend-setup-fastapi--uv)
8. [Frontend setup (React)](#frontend-setup-react)
9. [Configuration reference](#configuration-reference)
10. [Database design](#database-design)
11. [Face recognition rules](#face-recognition-rules)
12. [Roles and permissions](#roles-and-permissions)
13. [Scheduled jobs](#scheduled-jobs)
14. [Testing](#testing)
15. [Deployment notes](#deployment-notes)
16. [Privacy and security](#privacy-and-security)
17. [Troubleshooting](#troubleshooting)
18. [Contributing](#contributing)
19. [License](#license)

---

## Features

- Check-in and check-out by face recognition at a kiosk
- Guided face enrollment (3 to 10 templates per employee) with admin approval
- Face-quality gate (blur, size, lighting, angle) on every scan, plus an optional liveness hook for an anti-spoofing model (YuNet + SFace alone cannot detect photo/video attacks)
- Daily attendance summary: on time, late, incomplete, half day, absent, leave, holiday, day off
- Shift management with history, night shifts and holidays
- Leave requests and short hourly permissions with approval
- Attendance correction requests with a full audit trail
- Fallback check-in by PIN or QR, plus manual entry by HR
- Offline-tolerant kiosk (queued punches are synced without duplicates)
- Role-based access control (admin, HR, manager, employee)
- Reports and exports, notifications, audit log
- Biometric consent records and data-retention settings

## How it works

```mermaid
flowchart LR
    K[Kiosk - React + webcam] -->|frame / burst| API[FastAPI]
    A[Admin / HR / Employee UI - React] -->|REST + JWT| API
    API --> CV[YuNet detect -> quality check -> SFace embedding - OpenCV]
    CV --> M[In-memory matcher - cosine similarity]
    M --> DB[(PostgreSQL)]
    API --> DB
    J[Scheduled jobs] --> DB
```

1. **Enrollment:** HR starts an enrollment session, the camera captures a short burst of frames, and the best 5 are kept (quality gate, head-pose variety, no near-duplicates). An admin approves the session and the templates become active.
2. **Scan:** the kiosk sends a frame. The backend detects one face, checks quality (and liveness, if enabled), creates an L2-normalized 128-dimensional SFace embedding, and compares it with all active templates. Because vectors are normalized, cosine similarity is a dot product.
3. **Decision:** the best employee must exceed the **threshold** and beat the second-best employee by the **margin**. Cooldown and duplicate rules are applied. Every attempt is written to `scan_logs`.
4. **Record:** an immutable `attendance_events` row is stored, and the daily `attendance_records` summary is updated from the employee's shift.

## Project status

| Area | Status |
|---|---|
| Database models (27 tables), seed data | Provided and tested (mapper configuration + PostgreSQL DDL compile) |
| `core/` (config, database, security, deps) and `auth_service` | Provided and tested (15 tests on SQLite) |
| Services: face pipeline (YuNet + SFace), matcher, enrollment, recognition, attendance, leave, reports, notifications, settings, audit | Provided. 132 tests pass on SQLite using stand-ins for the OpenCV models; **not yet run with the real `.onnx` files or PostgreSQL** |
| Alembic migrations | To do: generate the first migration (see [Database migrations](#4-run-database-migrations)) |
| API routers, scheduled-job wiring (APScheduler), retention purge, scripts | To do |
| React frontend | To do (structure below is the recommended layout) |

Items marked "To do" in the folder structure below are the planned layout, not existing code.

---

## Folder structure

The repository is a monorepo with two apps.

```text
attendance/
├── README.md
├── .gitignore
├── docker-compose.yml              # PostgreSQL (and optionally the apps) for local development
│
├── backend/                        # FastAPI application (managed by uv)
│   ├── pyproject.toml              # dependencies and tool config (uv)
│   ├── uv.lock                     # locked versions - commit this file
│   ├── .python-version             # e.g. 3.12
│   ├── .env.example                # copy to .env
│   ├── alembic.ini
│   │
│   ├── alembic/
│   │   ├── env.py                  # imports app.models so autogenerate sees every table
│   │   └── versions/               # migration files
│   │
│   ├── app/
│   │   ├── main.py                 # FastAPI app, CORS, router registration, lifespan
│   │   │
│   │   ├── core/
│   │   │   ├── config.py           # Settings (pydantic-settings, reads .env)
│   │   │   ├── database.py         # engine, SessionLocal, Base (with naming convention)
│   │   │   ├── clock.py            # utcnow(), as_utc()
│   │   │   ├── security.py         # password hashing, token creation and hashing
│   │   │   └── deps.py             # get_db, get_current_user, require_permission
│   │   │
│   │   ├── models/                 # SQLAlchemy models, one file per table (provided)
│   │   │   ├── __init__.py         # imports every model
│   │   │   ├── mixins.py           # TimestampMixin, str_enum helper
│   │   │   ├── enums.py
│   │   │   ├── associations.py     # user_roles, role_permissions
│   │   │   ├── user.py  role.py  permission.py  auth_session.py
│   │   │   ├── department.py  position.py  employee.py
│   │   │   ├── face_template.py  enrollment_session.py  consent.py
│   │   │   ├── shift.py  employee_shift.py  holiday.py
│   │   │   ├── leave_type.py  leave_request.py
│   │   │   ├── device.py  device_heartbeat.py  scan_log.py
│   │   │   ├── attendance_event.py  attendance_record.py
│   │   │   ├── attendance_correction.py  attendance_snapshot.py
│   │   │   ├── notification.py  system_setting.py  audit_log.py
│   │   │   └── seed_data.py        # default settings, permissions, roles, leave types
│   │   │
│   │   ├── schemas/                # Pydantic request/response models (to do)
│   │   │   ├── auth.py  employee.py  enrollment.py  attendance.py
│   │   │   ├── leave.py  shift.py  device.py  report.py  settings.py
│   │   │
│   │   ├── api/                    # HTTP layer (to do)
│   │   │   └── v1/
│   │   │       ├── router.py       # includes all routers under /api/v1
│   │   │       ├── auth.py         # login, logout, refresh, me
│   │   │       ├── users.py  roles.py
│   │   │       ├── employees.py  departments.py  positions.py
│   │   │       ├── enrollment.py   # start, upload frames, submit, review
│   │   │       ├── kiosk.py        # scan endpoint used by devices (device API key auth)
│   │   │       ├── attendance.py   # records, events, today, corrections
│   │   │       ├── shifts.py  holidays.py  leave.py
│   │   │       ├── devices.py  reports.py  notifications.py
│   │   │       ├── settings.py  audit.py
│   │   │
│   │   ├── services/               # business logic (no HTTP code here) - all provided and tested
│   │   │   ├── auth_service.py         # login, lockout, sessions
│   │   │   ├── settings_service.py     # runtime settings (system_settings table) with cache
│   │   │   ├── audit_service.py        # audit trail
│   │   │   ├── notification_service.py # in-app alerts, offline-device and spike checks
│   │   │   ├── face_quality.py         # blur / size / light / head pose from YuNet landmarks
│   │   │   ├── face_recognition.py     # YuNet + SFace pipeline (OpenCV): image -> embedding
│   │   │   ├── face_matcher.py         # in-memory template matrix, cosine matching
│   │   │   ├── enrollment_service.py   # guided enrollment, review, consent withdrawal
│   │   │   ├── recognition_service.py  # scan flow: frames -> decision -> scan log + punch
│   │   │   ├── attendance_service.py   # shifts, punches, daily records, corrections, nightly job
│   │   │   ├── leave_service.py        # leave and permission requests, balances, approval
│   │   │   └── report_service.py       # daily/monthly reports, present now, scan quality, CSV
│   │   │
│   │   ├── ml_models/              # ONNX files - NOT committed to git
│   │   │   ├── face_detection_yunet_2023mar.onnx
│   │   │  # Face Recognition Attendance System

ttendance system for organizations with hundreds of employees. Employees check in and out by looking at a camera. The backend detects the face, creates an embedding with OpenCV's SFace model (after YuNet face detection), and matches it against enrolled faces using cosine similarity.

Layer
Technology
Frontend
React (Vite + TypeScript)
Backend
FastAPI (Python 3.12+), managed with uv
Database
PostgreSQL 15+
Computer vision
OpenCV: YuNet face detector + SFace face recognizer (ONNX models, run by cv2)
ORM / migrations
SQLAlchemy 2.0 + Alembic

---

￼## Table of contents

1. [Features](#features)
2. [How it works](#how-it-works)
3. [Project status](#project-status)
4. [Folder structure](#folder-structure)
5. [Prerequisites](#prerequisites)
6. [Quick start](#quick-start)
7. [Backend setup (FastAPI + uv)](#backend-setup-fastapi--uv)
8. [Frontend setup (React)](#frontend-setup-react)
9. [Configuration reference](#configuration-reference)
10. [Database design](#database-design)
11. [Face recognition rules](#face-recognition-rules)
12. [Roles and permissions](#roles-and-permissions)
13. [Scheduled jobs](#scheduled-jobs)
14. [Testing](#testing)
15. [Deployment notes](#deployment-notes)
16. [Privacy and security](#privacy-and-security)
17. [Troubleshooting](#troubleshooting)
18. [Contributing](#contributing)
19. [License](#license)

---

￼## Features

- Check-in and check-out by face recognition at a kiosk
- Guided face enrollment (3 to 10 templates per employee) with admin approval
- Face-quality gate (blur, size, lighting, angle) on every scan, plus an optional liveness hook for an anti-spoofing model (YuNet + SFace alone cannot detect photo/video attacks)
- Daily attendance summary: on time, late, incomplete, half day, absent, leave, holiday, day off
- Shift management with history, night shifts and holidays
- Leave requests and short hourly permissions with approval
- Attendance correction requests with a full audit trail
- Fallback check-in by PIN or QR, plus manual entry by HR
- Offline-tolerant kiosk (queued punches are synced without duplicates)
- Role-based access control (admin, HR, manager, employee)
- Reports and exports, notifications, audit log
- Biometric consent records and data-retention settings
 └── face_recognition_sface_2021dec.onnx
│   │   │
│   │   ├── jobs/                   # scheduled tasks (to do)
│   │   │   ├── scheduler.py        # APScheduler setup
│   │   │   ├── daily_records.py    # create absent / holiday / day-off / leave rows
│   │   │   └── retention.py        # purge old scan logs, snapshots, heartbeats
│   │   │
│   │   └── utils/                  # time zone helpers, image decoding, pagination
│   │
│   ├── scripts/
│   │   ├── seed.py                 # loads seed_data.py into the database
│   │   └── create_admin.py         # creates the first superuser
│   │
│   ├── storage/                    # punch snapshots, signed consent forms - NOT committed
│   │
│   └── tests/                      # provided: 132 tests (SQLite) + 1 optional real-model test
│       ├── conftest.py  factories.py
│       ├── test_core.py  test_settings_service.py
│       ├── test_face_quality.py  test_face_recognition.py  test_face_matcher.py
│       ├── test_enrollment_service.py  test_recognition_service.py
│       ├── test_attendance_service.py  test_leave_service.py
│       ├── test_report_service.py  test_notification_service.py
│       └── test_api_*.py           # to do, with the routers
│
└── frontend/                       # React application (Vite + TypeScript)
    ├── package.json
    ├── package-lock.json
    ├── vite.config.ts
    ├── tsconfig.json
    ├── index.html
    ├── .env.example                # copy to .env
    │
    ├── public/
    │
    └── src/
        ├── main.tsx                # entry point
        ├── App.tsx                 # providers (Router, React Query, Auth)
        │
        ├── api/                    # API client
        │   ├── client.ts           # axios instance, base URL, auth header, 401 handling
        │   ├── auth.ts  employees.ts  enrollment.ts  attendance.ts
        │   ├── leave.ts  shifts.ts  devices.ts  reports.ts  settings.ts
        │
        ├── routes/
        │   ├── index.tsx           # route table
        │   └── ProtectedRoute.tsx  # login + permission guard
        │
        ├── store/                  # auth state (Zustand or Context)
        │
        ├── features/               # one folder per business area
        │   ├── auth/               # login page, password change
        │   ├── dashboard/          # today's presence, late and absent counts
        │   ├── employees/          # list, form, detail
        │   ├── enrollment/         # guided capture UI, review screen
        │   ├── kiosk/              # full-screen camera scan screen
        │   ├── attendance/         # records table, calendar, corrections
        │   ├── leave/              # request form, approvals
        │   ├── shifts/             # shifts, assignments, holidays
        │   ├── reports/            # filters, charts, export
        │   ├── devices/            # device list, status, heartbeats
        │   ├── settings/           # threshold, cooldown, retention
        │   └── audit/              # audit log viewer
        │
        ├── components/             # shared UI: Table, Modal, Form fields, Layout, Camera
        ├── hooks/                  # useCamera, usePermission, useDebounce
        ├── types/                  # TypeScript types matching API schemas
        └── utils/                  # date/time formatting, constants
```

Suggested `.gitignore` entries: `.env`, `.venv/`, `__pycache__/`, `backend/app/ml_models/*.onnx`, `backend/storage/`, `frontend/node_modules/`, `frontend/dist/`.

---

## Prerequisites

| Tool | Version | Notes |
|---|---|---|
| Python | 3.12 or newer | uv can install it for you |
| [uv](https://docs.astral.sh/uv/) | latest | Python package and project manager |
| PostgreSQL | 15 or newer | needs the `btree_gist` extension (included in the standard contrib package) |
| Node.js | 20 LTS or newer | for the frontend |
| npm | 10 or newer | or use pnpm / yarn |
| Webcam | any | browsers allow camera access only on `localhost` or HTTPS |
| Face models | see below | `face_detection_yunet_2023mar.onnx` and `face_recognition_sface_2021dec.onnx` (OpenCV Zoo) |

Install uv:

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

---

## Quick start

```bash
git clone <your-repository-url> attendance
cd attendance

# 1. database
docker compose up -d db            # or use an existing PostgreSQL (see below)

# 2. backend
cd backend
cp .env.example .env               # then edit SECRET_KEY and DATABASE_URL
uv sync
uv run alembic upgrade head
uv run python scripts/seed.py
uv run python scripts/create_admin.py
uv run fastapi dev app/main.py     # http://localhost:8000/docs

# 3. frontend (new terminal)
cd frontend
cp .env.example .env
npm install
npm run dev                        # http://localhost:5173
```

---

## Backend setup (FastAPI + uv)

### 1. Create the PostgreSQL database

Using Docker (a ready-made `docker-compose.yml` snippet):

```yaml
# docker-compose.yml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_USER: attendance
      POSTGRES_PASSWORD: change_me
      POSTGRES_DB: attendance
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

Or on an existing PostgreSQL server:

```sql
CREATE USER attendance WITH PASSWORD 'change_me';
CREATE DATABASE attendance OWNER attendance;
\c attendance
CREATE EXTENSION IF NOT EXISTS btree_gist;   -- required by shift and leave overlap constraints
```

`btree_gist` needs a superuser to create. The first migration also runs this command, so either run it once as a superuser, or give the migration user enough rights.

### 2. Set up the Python project with uv

If you are starting the project from scratch:

```bash
cd backend
uv init --app --python 3.12
uv add "fastapi[standard]" "sqlalchemy>=2.0" "psycopg[binary]" alembic \
       pydantic-settings numpy "opencv-python-headless>=4.8" \
       argon2-cffi python-multipart apscheduler tzdata
uv add --dev pytest httpx ruff
```

Notes on the packages:

- `psycopg[binary]` is the PostgreSQL driver. Use the URL scheme `postgresql+psycopg://`.
- `opencv-python-headless` is the right choice for a server (no GUI libraries needed).
- YuNet and SFace run through OpenCV's own DNN module (`cv2.FaceDetectorYN`, `cv2.FaceRecognizerSF`), so `onnxruntime` is **not** needed. Use a recent OpenCV (4.8 or newer is recommended for the 2023mar YuNet file).
- `argon2-cffi` hashes passwords and PINs.
- `tzdata` provides time zone data (required on Windows for `TIMEZONE`).

If the repository already has `pyproject.toml` and `uv.lock`, just run:

```bash
cd backend
uv sync
```

This creates `.venv/` and installs the exact locked versions.

### 3. Configure environment variables

```bash
cp .env.example .env
```

Example `.env`:

```env
# --- app ---
APP_NAME=Face Attendance
ENVIRONMENT=development
SECRET_KEY=replace-with-a-long-random-string
CORS_ORIGINS=http://localhost:5173
TIMEZONE=Africa/Addis_Ababa

# --- database ---
DATABASE_URL=postgresql+psycopg://attendance:change_me@localhost:5432/attendance

# --- auth ---
ACCESS_TOKEN_EXPIRE_MINUTES=60
MAX_FAILED_LOGINS=5
LOCKOUT_MINUTES=15

# --- face recognition (OpenCV YuNet + SFace) ---
ML_MODEL_DIR=./app/ml_models
FACE_DETECTOR_MODEL=face_detection_yunet_2023mar.onnx
FACE_RECOGNIZER_MODEL=face_recognition_sface_2021dec.onnx
FACE_MODEL_NAME=sface
FACE_MODEL_VERSION=2021dec
BLUR_THRESHOLD=60

# --- storage ---
STORAGE_DIR=./storage
```

Generate a secret key:

```bash
uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Recognition thresholds (match threshold, margin, cooldown, retention) are **not** in `.env`. They live in the `system_settings` table so an admin can change them from the UI without redeploying.

### 4. Run database migrations

`app/core/database.py` already defines the constraint naming convention. Make sure `alembic/env.py` imports `app.models` and sets `target_metadata = Base.metadata`.

Create the first migration:

```bash
uv run alembic revision --autogenerate -m "initial schema"
```

Open the generated file and add this line at the top of `upgrade()`, before any table is created:

```python
op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
```

Apply it:

```bash
uv run alembic upgrade head
```

For later changes: edit the models, run `alembic revision --autogenerate -m "describe change"`, review the file, then `alembic upgrade head`.

### 5. Seed default data and create the first admin

```bash
uv run python scripts/seed.py          # settings, permissions, roles, leave types
uv run python scripts/create_admin.py  # first superuser
```

`scripts/seed.py` reads `app/models/seed_data.py`. Use "insert if missing" logic so it can be run safely more than once.

### 6. Add the face models

Put these two files in `backend/app/ml_models/` (git-ignored):

| Purpose | File | Notes |
|---|---|---|
| Face detection | `face_detection_yunet_2023mar.onnx` | YuNet: face box, 5 landmarks and a confidence score |
| Face recognition | `face_recognition_sface_2021dec.onnx` | SFace: 128-dimensional embedding |

Both come from the [OpenCV Zoo](https://github.com/opencv/opencv_zoo) (`models/face_detection_yunet`, `models/face_recognition_sface`). Check their licenses before commercial use.

> **Git LFS warning:** the OpenCV Zoo stores `.onnx` files with Git LFS. If a downloaded file is only about 130 bytes and starts with `version https://git-lfs...`, it is an LFS *pointer*, not the model. Use `git lfs pull`, or download the file from the GitHub web page.

Set `FACE_MODEL_NAME` and `FACE_MODEL_VERSION` in `.env`. They are stored with every template. **Embeddings from different models are not comparable**: if you change the recognition model, update both values and re-enroll all employees (the matcher ignores templates from another model).

Load the models and the template matrix when the API starts, for example in `app/main.py`:

```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.core.database import session_scope
from app.services import recognition_service
from app.services.face_recognition import face_service

@asynccontextmanager
async def lifespan(app: FastAPI):
    with session_scope() as db:
        recognition_service.startup(db)    # loads YuNet + SFace and all active templates
    yield
    face_service.close()

app = FastAPI(lifespan=lifespan)
```

After every enrollment approval, template deletion, consent withdrawal or employee deactivation, call `recognition_service.reload_matcher(db)` so scans use the new data.

### 7. Run the backend

```bash
uv run fastapi dev app/main.py        # development, auto-reload
uv run fastapi run app/main.py        # production-style, no reload
```

- API: <http://localhost:8000>
- Interactive docs (Swagger): <http://localhost:8000/docs>
- ReDoc: <http://localhost:8000/redoc>

### Useful uv commands

| Task | Command |
|---|---|
| Install everything | `uv sync` |
| Add a package | `uv add <package>` |
| Add a dev package | `uv add --dev <package>` |
| Remove a package | `uv remove <package>` |
| Run a command in the project environment | `uv run <command>` |
| Update the lock file | `uv lock --upgrade` |
| Show the dependency tree | `uv tree` |
| Lint and format | `uv run ruff check . && uv run ruff format .` |

Do not use `pip install` inside the project. Use `uv add` so `pyproject.toml` and `uv.lock` stay in sync.

---

## Frontend setup (React)

### 1. Create the project (only if starting from scratch)

```bash
npm create vite@latest frontend -- --template react-ts
cd frontend
npm install react-router-dom @tanstack/react-query axios zustand
npm install react-hook-form zod @hookform/resolvers
npm install recharts date-fns
npm install -D @types/node
```

Suggested UI options: Tailwind CSS, Material UI, or Ant Design. Pick one and use it consistently.

If the repository already contains the frontend, run `npm install` in `frontend/`.

### 2. Configure environment variables

```bash
cp .env.example .env
```

```env
VITE_API_BASE_URL=http://localhost:8000/api/v1
VITE_APP_NAME=Face Attendance
```

Only variables that start with `VITE_` are exposed to the browser. Never put secrets in the frontend.

### 3. Run the frontend

```bash
npm run dev        # http://localhost:5173
npm run build      # production build in dist/
npm run preview    # preview the production build
npm run lint
```

### 4. Camera access

Browsers allow `navigator.mediaDevices.getUserMedia` only on `http://localhost` or on **HTTPS**. For a kiosk on another machine, serve the frontend over HTTPS (for example behind Nginx or Caddy with a certificate), otherwise the camera will not start.

Kiosk tips: run the browser in full-screen kiosk mode, disable sleep on the device, and use a fixed camera position with even front lighting.

### 5. Main screens

| Screen | Who uses it |
|---|---|
| Login | everyone |
| Kiosk (scan) | shared device at the entrance |
| Dashboard | HR, managers |
| Employees and enrollment | HR |
| Attendance records and corrections | HR, managers, employees (own data) |
| Leave requests and approvals | employees, managers, HR |
| Shifts and holidays | HR |
| Reports | HR, managers |
| Devices, settings, audit log | admin |

---

## Configuration reference

### Backend `.env`

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | yes | SQLAlchemy URL, `postgresql+psycopg://user:pass@host:5432/db` |
| `SECRET_KEY` | yes | long random string used for signing |
| `CORS_ORIGINS` | yes | comma-separated frontend origins |
| `TIMEZONE` | yes | organization time zone (data is stored in UTC) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | no | login session lifetime (default 60) |
| `MAX_FAILED_LOGINS`, `LOCKOUT_MINUTES` | no | lock an account after N wrong passwords (default 5 / 15 min) |
| `TRUST_PROXY_HEADERS` | no | `true` only behind your own reverse proxy, to read `X-Forwarded-For` |
| `ML_MODEL_DIR` | no | folder with the `.onnx` files (default `backend/app/ml_models`) |
| `FACE_DETECTOR_MODEL`, `FACE_RECOGNIZER_MODEL` | no | model file names (defaults: the YuNet and SFace files above) |
| `BLUR_THRESHOLD` | no | minimum Laplacian variance of the face crop (default 60). Keep the value you already tuned. |
| `FACE_MODEL_NAME`, `FACE_MODEL_VERSION` | yes | recorded with every template |
| `STORAGE_DIR` | no | where snapshots and consent files are stored |

### Runtime settings (database table `system_settings`)

| Key | Default | Meaning |
|---|---|---|
| `face.match_threshold` | 0.363 | minimum SFace cosine similarity (OpenCV's default; tune with real data) |
| `face.match_margin` | 0.05 | best score must beat the runner-up by this much |
| `face.liveness_enabled` | false | require a liveness check (needs an anti-spoofing model, see below) |
| `face.liveness_threshold` | 0.80 | minimum liveness score when enabled |
| `face.min_quality` | 0.60 | minimum quality score (0-1: detection confidence, size, sharpness, frontality) |
| `face.confirm_frames` | 3 | consecutive frames that must agree |
| `face.enroll_min_templates` | 3 | minimum templates to approve enrollment |
| `face.enroll_target_templates` | 5 | frames kept from a capture |
| `face.enroll_max_templates` | 10 | maximum active templates per employee |
| `face.enroll_duplicate_similarity` | 0.98 | skip near-duplicate frames |
| `scan.cooldown_seconds` | 120 | ignore repeat scans inside this window |
| `retention.scan_log_days` | 180 | scan-log retention |
| `retention.snapshot_days` | 30 | snapshot retention |
| `retention.heartbeat_days` | 30 | device heartbeat retention |
| `attendance.half_day_minutes` | 240 | below this worked time the day counts as half day (a shift's `min_full_day_minutes` overrides it) |

The thresholds are starting values only. Measure false accepts and false rejects on your own staff before going live.

---

## Database design

PostgreSQL, 27 tables, SQLAlchemy 2.0 models in `backend/app/models/` (one file per table).

| Group | Tables |
|---|---|
| Access control | `users`, `roles`, `permissions`, `user_roles`, `role_permissions`, `auth_sessions` |
| Organization | `departments`, `positions`, `employees` |
| Face data | `face_templates`, `enrollment_sessions`, `consents` |
| Scheduling | `shifts`, `employee_shifts`, `holidays`, `leave_types`, `leave_requests` |
| Devices | `devices`, `device_heartbeats` |
| Attendance | `scan_logs`, `attendance_events`, `attendance_records`, `attendance_corrections`, `attendance_snapshots` |
| System | `notifications`, `system_settings`, `audit_logs` |

Key design decisions:

- All timestamps are `timestamptz`. Store UTC, convert to the organization time zone for display and for late/on-time calculation.
- `attendance_events` are immutable raw punches. `attendance_records` is a derived daily summary, one row per employee per day.
- For night shifts, `work_date` is the day the shift **starts**.
- Face embeddings are stored as L2-normalized float32 bytes, with the model name and version.
- History tables use `ON DELETE RESTRICT`: deactivate an employee instead of deleting. Face data uses `CASCADE`, so deleting an employee also deletes their biometrics.
- Exclusion constraints stop overlapping shift periods and overlapping approved leave (requires `btree_gist`).
- Enums are stored as `VARCHAR` plus a `CHECK` constraint, so adding a value is a simple migration.

---

## Face recognition rules

| Rule | Value |
|---|---|
| Templates per employee | minimum 3, recommended 5, maximum 10 active |
| New templates | stay inactive until an admin approves the session |
| Match decision | best score >= threshold **and** best - second-best >= margin |
| Multi-frame check | the kiosk sends a burst of frames; at least `face.confirm_frames` must be sent and must agree on one employee |
| Embedding vectors | SFace: 128 x float32 (512 bytes), L2-normalized, so cosine similarity = dot product |
| Quality gate | every enrollment frame and every scan frame is checked for blur, face size, brightness and angle |
| Enrollment frames | each good frame is its own template (not averaged), so one odd photo cannot blur an identity |
| Matching | all active templates are held in memory as one matrix; reload after any template change |
| Model change | re-enroll all employees |
| Auto-adding templates after successful scans | not allowed (it can poison an employee's templates) |

At a few hundred employees, in-memory matching with NumPy is fast enough. pgvector is only worth considering at tens of thousands of templates.

---

## Roles and permissions

Permissions are `resource:action` pairs (for example `attendance:read`, `face:review`). Default roles from `seed_data.py`:

| Role | Typical access |
|---|---|
| `admin` | everything (superuser) |
| `hr` | employees, face enrollment, attendance, shifts, leave and correction review, reports, audit log |
| `manager` | read employees and attendance, review corrections and leave, read reports |
| `employee` | own attendance, request corrections and leave |

Kiosks authenticate with a per-device API key (stored hashed in `devices.api_key_hash`), not with a user login.

---

## Scheduled jobs

The job logic exists as service functions; wiring them into a scheduler (APScheduler or similar) is still to do.

| Job | Suggested schedule | Function |
|---|---|---|
| Daily records | every 30 minutes from the end of the earliest shift until the next morning (it only touches days whose shift has ended, and is safe to repeat) | `attendance_service.run_nightly(db)`: creates absent / holiday / day-off / on-leave rows, marks missing check-outs as `incomplete` |
| Offline devices | every few minutes | `notification_service.check_offline_devices(db)` |
| Suspicious scans | every 15 minutes | `notification_service.check_unknown_face_spikes(db)` |
| Notification cleanup | nightly | `notification_service.purge_old(db, days)` |
| Retention (scan logs, snapshots, heartbeats) | nightly | **to do**: delete rows older than the `retention.*` settings |

Run the scheduler inside the FastAPI process for a single instance, or in a separate worker process if you run several API instances (otherwise jobs run more than once).

---|---|---|
| Daily records | every night after the last shift ends | creates `attendance_records` for absent, holiday, day-off and on-leave days; marks missing check-outs as `incomplete` |
| Retention | nightly | deletes expired snapshots, old scan logs and old heartbeats according to the settings |
| Device monitor | every few minutes | raises a notification when a device stops sending heartbeats or its clock is off |

Run the scheduler inside the FastAPI process for a single instance, or in a separate worker process if you run several API instances (otherwise jobs run more than once).

---

## Testing

Backend:

```bash
cd backend
uv run pytest                                   # all tests
uv run pytest tests/test_recognition_service.py -v
```

The tests run on SQLite, so they need no database server. PostgreSQL-only constraints (overlap exclusion constraints, the `working_days` check) are skipped there and must be verified against a real PostgreSQL database. `test_real_models_load_and_embed` runs only when the two `.onnx` files are present in `app/ml_models/`; the other face tests use stand-ins for the OpenCV detector and recognizer.

Frontend:

```bash
cd frontend
npm test
```

Before go-live, also test with real people:

- false accept and false reject rates for your own staff
- different lighting, glasses, masks, hats
- people who look alike (siblings, twins)
- night shifts, holidays, shift changes in the middle of a month
- network loss at the kiosk and sync afterwards

Start with a pilot in one department.

---

## Deployment notes

- Run PostgreSQL with daily backups, and test restores.
- Serve everything over HTTPS. The kiosk camera requires it.
- Put Nginx or Caddy in front of the API and serve the built frontend (`frontend/dist`) as static files.
- Use `uv run fastapi run app/main.py` (or Uvicorn / Gunicorn with Uvicorn workers) behind the proxy.
- Set `ENVIRONMENT=production`, a strong `SECRET_KEY`, and restrictive `CORS_ORIGINS`.
- Keep `.env`, model files and `storage/` out of git. Encrypt backups.
- Synchronize server and kiosk clocks (NTP).
- Monitor device heartbeats, scan failure rates and database health.

---

## Privacy and security

Face data is biometric personal data. Many countries regulate it strictly, so check your local data-protection law before deployment.

- Get written consent and store it in `consents` before enrollment (the enrollment service enforces this).
- Keep a retention policy: delete templates when an employee leaves, and purge old logs and snapshots.
- Store punch snapshots only if the employee consented, keep them in restricted storage, and let them expire.
- Hash passwords and PINs with Argon2. Login sessions use random opaque tokens, and only an HMAC hash of each token is stored, so a database leak does not expose usable tokens. Never store plain text.
- Restrict who can view, approve and delete biometric data, and record every such action in `audit_logs`.
- Rate-limit the kiosk scan endpoint and use per-device API keys.
- YuNet + SFace cannot tell a live face from a photo or video. Either plug an anti-spoofing model into `recognition_service.set_liveness_checker(...)` and enable `face.liveness_enabled`, or run the kiosk where a person can supervise it.

---

## Troubleshooting

| Problem | Likely cause and fix |
|---|---|
| `type "gist" ... btree_gist` or an `EXCLUDE` constraint error in the migration | The extension is missing. Run `CREATE EXTENSION IF NOT EXISTS btree_gist;` as a superuser. |
| `ModuleNotFoundError: No module named 'app'` | Run commands from the `backend/` folder and use `uv run ...`. |
| Camera does not start in the browser | Use `http://localhost` or HTTPS, and allow camera permission. |
| CORS error in the browser console | Add the frontend URL to `CORS_ORIGINS` in the backend `.env`. |
| Many "unknown face" results | Check lighting, enrollment quality and the threshold. Review `scan_logs` scores. |
| Look-alike employees confused | Raise `face.match_margin` and enroll more varied templates. |
| Everyone fails after changing the recognition model | Embeddings are model-specific. Update `FACE_MODEL_NAME`/`FACE_MODEL_VERSION` and re-enroll all employees. |
| `FileNotFoundError: YuNet model not found` | The `.onnx` file is missing from `backend/app/ml_models/`, or `ML_MODEL_DIR` is wrong. |
| OpenCV error when loading a model | The file is probably a Git LFS pointer (about 130 bytes). Download the real file. |
| Many `low_quality` scans | Check lighting and camera focus, then look at `blur_score`/`quality_score` in `scan_logs` before changing `BLUR_THRESHOLD` or `face.min_quality`. |
| Wrong late/on-time results | Check `TIMEZONE`, server and kiosk clocks, and the employee's shift assignment dates. |
| Alembic does not detect a table | Make sure the model is imported in `app/models/__init__.py`. |
| `psycopg` import or connection error | Use `postgresql+psycopg://` in `DATABASE_URL` and confirm the database is reachable. |

---

## Contributing

1. Create a branch: `git checkout -b feature/short-description`
2. Backend: `uv run ruff check . && uv run ruff format . && uv run pytest`
3. Frontend: `npm run lint && npm test`
4. Database changes: update the model, generate an Alembic migration, review it, and commit it with the model change.
5. Open a pull request that describes the change and how it was tested.

---

## License

Add your license here (for example MIT or a proprietary license). Check the licenses of the YuNet and SFace models as well.
