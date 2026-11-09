# Face Attendance System API

FastAPI backend for the Phase 1 face-attendance MVP. The service uses YuNet
for face detection and SFace for face embeddings. It stores embeddings only;
enrollment photos are processed in memory and are not persisted.

## Phase 1 API

- `POST /api/employees` — enroll an employee with at least three multipart
  photos
- `GET /api/employees` — list active employees
- `GET /api/employees/{id}` — retrieve an employee
- `PUT /api/employees/{id}` — edit employee details
- `DELETE /api/employees/{id}` — deactivate an employee and remove its face
  template
- `POST /api/employees/{id}/faces` — replace an employee's face template
- `POST /api/attendance/check-in` — identify an active employee and record a
  server-side check-in
- `POST /api/attendance/check-out` — identify an active employee and record a
  server-side check-out
- `GET /api/attendance?day=YYYY-MM-DD` — return records and active employees
  absent for that day
- `GET /api/health` — report API and face-model availability

Enrollment accepts three to five images. Every accepted image must contain
exactly one face, be decodable, and pass the blur-quality threshold. Images
are size-limited and are processed in memory only. Duplicate detection compares
the averaged enrollment embedding against existing employees.
Attendance scans use the largest detected face, as specified by the design.
Face recognition uses the SFace cosine threshold of `0.363`.

The fixed Phase 1 rules are configurable with environment variables:

- `SHIFT_START_TIME` (default `09:00`)
- `SHIFT_GRACE_MINUTES` (default `15`)
- `MINIMUM_CHECKOUT_GAP_SECONDS` (default `60`)
- `MAX_ENROLLMENT_PHOTOS` (default `7`)
- `MAX_PHOTO_BYTES` (default `5242880`)
- `BLUR_THRESHOLD` (default `40`)

Run the API with:

```bash
uv run uvicorn app.app:app --reload
```

Apply database migrations with Alembic before production use:

```bash
uv run alembic upgrade head
```

Create the first HR administrator after migrating:

```bash
uv run python scripts/create_admin.py admin
```

Phase 2 adds bearer-token login, role-protected employee and attendance
endpoints, configurable shifts and assignments, holidays, and correction
requests. Managers are limited to their department; HR administrators manage
shifts, holidays, employees, and correction decisions.
