# Attendance System: Design by Phases

Oct 20, 2026 · @Boss

## Overview

The system records check-in and check-out for 40 employees automatically from a camera scan, then gives HR daily records and monthly reports. It runs as one web app on a single small server.

**Users and roles**

- **Employee**: scans in and out, views their own records, requests leave or corrections.
- **Manager**: approves leave and corrections for their team.
- **HR / Admin**: enrolls employees, sets shifts and rules, exports reports.

**Stack**: FastAPI backend, PostgreSQL database, OpenCV (YuNet face detector + SFace recognizer), browser front end using the camera over HTTPS.

**Phases at a glance** (time is a rough estimate for 1-2 developers)

| Phase | Goal | Suggested time |
| --- | --- | --- |
| 1. Core MVP | Enroll faces, scan, record check-in/out | 2 weeks |
| 2. Rules and access | Login, roles, shifts, holidays, corrections | 2 weeks |
| 3. Leave and approvals | Leave requests and manager approval | 1-2 weeks |
| 4. Reports and alerts | Monthly reports, dashboard, notifications | 2 weeks |
| 5. Hardening | Liveness, audit trail, backups, deployment | 2 weeks |

## How the system works

Every click on Check in or Check out turns one camera frame into an identity and, when the action is allowed, into a time stamped by the server.

1. **Enroll**: HR captures 3-5 photos per employee. The server computes one face embedding (a vector of 128 numbers) and stores it. The photos themselves are not kept.
2. **Click**: the employee clicks **Check in** or **Check out**, and the page sends one camera frame with the chosen action.
3. **Detect and embed**: a neural network finds the largest face in the frame, and a second one turns it into an embedding.
4. **Match**: the embedding is compared with every stored one by cosine similarity. The best score wins if it is above the threshold (0.363 by default).
5. **Validate and record**: the server checks the action is allowed (one check-in per day, check-out only after a check-in) and writes the time from its own clock, never the browser's.
6. **Review**: employees see their own days. Managers and HR fix mistakes through correction requests, and reports are built from the records.

**Components**: the browser (scan page and admin pages) talks to the FastAPI server, which holds the OpenCV models in memory and reads and writes PostgreSQL. 40 employees means one small server is enough.

&#91;embedded content: scan decision flow · 3 decisions, 4 outcomes\]

Each click passes three checks. A failed face or match check is logged in `scan_logs` for threshold tuning; only an allowed action writes the time.

## Face recognition: the machine learning behind it

Two pre-trained neural networks do the recognition. Your system only stores and compares their outputs; it never trains anything.

| Stage | Method | Learns? |
| --- | --- | --- |
| Detection | YuNet, a small convolutional neural network (CNN): outputs a face box, 5 landmark points and a confidence score | Pre-trained |
| Alignment | Geometry: rotate and scale the face to a standard 112 x 112 crop using the landmarks | No |
| Embedding | SFace, a CNN that turns the aligned face into 128 numbers | Pre-trained |
| Matching | Cosine similarity between two embeddings, compared with a threshold (0.363) | No |
| Decision | Server rules: is the action allowed, and the time from the server clock | No |

**What an embedding is**: a list of 128 numbers describing a face. The network was trained so that photos of the same person give vectors pointing in nearly the same direction, and different people point apart. The numbers are not readable features, and the photo cannot be rebuilt from them.

**Cosine similarity** measures the angle between two vectors: 1 means the same direction, 0 means unrelated. The best score across all employees must be above the threshold.

**What follows from this**

- Adding the 41st employee needs no retraining: enrollment only computes and stores an embedding.
- The threshold trades two errors: too low accepts the wrong person, too high rejects the right one. Tune it with `scan_logs`.
- These networks compare face patterns only, so a printed photo can pass without a liveness check (Phase 5).

## Adding employees (enrollment)

Only HR/Admin can enroll an employee, and each employee ends up with one face template created in a single request.

1. **Create the profile**: admin enters name, employee code, department and email, and confirms the employee gave consent.
2. **Capture 3-5 photos** in the browser: straight, slightly left, slightly right, in normal office light.
3. **Quality check on the server**: each photo must contain exactly one clear face. Photos with no face, several faces or a blurry face are skipped. At least 3 usable photos are needed (suggested).
4. **Duplicate check**: the new face is compared with all enrolled templates. A match above the threshold rejects the enrollment and names the existing employee, so nobody is enrolled twice.
5. **Save**: the usable embeddings are averaged into one template and stored in `face_templates`. The photos are discarded.
6. **Test**: the new employee clicks Check in once and admin confirms they are recognized.

**Later changes**

| Situation | What to do |
| --- | --- |
| Recognition keeps failing (new glasses, beard, a different look) | Admin re-enrolls with new photos; the old template is replaced |
| Employee changes department or shift | Edit the profile; no new photos needed |
| Employee leaves | Set inactive and delete the face template; keep the attendance records |

## Phase 1: Core MVP (enroll, scan, record)

Phase 1 delivers a working system where an admin enrolls faces and employees click Check in or Check out. Rules are fixed in config (start time 09:00, 15 minutes grace).

**Database tables**

| Table | Key columns |
| --- | --- |
| employees | id, employee\_code (unique), full\_name, department, email, consent\_at, active, created\_at |
| face\_templates | id, employee\_id (FK), embedding (bytea, 128 float32), created\_at |
| attendance\_records | id, employee\_id (FK), work\_date, check\_in, check\_out, status (on\_time, late), match\_score. Unique on (employee\_id, work\_date) |
| scan\_logs | id, scanned\_at, matched\_employee\_id (nullable), score, action (check\_in, check\_out), result (matched, unmatched, no\_face, refused) |

`scan_logs` keeps every attempt, so you can tune the threshold with real data.

**Endpoints**

| Method | Path | Who | Purpose |
| --- | --- | --- | --- |
| POST | /api/employees | Admin | Create employee with photos (multipart); quality and duplicate checks, then store the template |
| GET | /api/employees | Admin | List employees |
| GET | /api/employees/{id} | Admin | One employee |
| PUT | /api/employees/{id} | Admin | Edit details |
| DELETE | /api/employees/{id} | Admin | Deactivate and remove embedding |
| POST | /api/employees/{id}/faces | Admin | Re-enroll: replace the stored embedding |
| POST | /api/attendance/check-in | Employee | Send a frame; the server checks the face and the rules, then stamps the check-in time |
| POST | /api/attendance/check-out | Employee | Send a frame; the server checks the face and the rules, then stamps the check-out time |
| GET | /api/attendance?day= | Admin | Present and absent for a day |
| GET | /api/health | Any | Server and model status |

**Done when**: all 40 employees are enrolled and a check-in click records the right person in under 2 seconds.

## Phase 2: Rules and access control

Phase 2 adds login with roles, real shift and holiday rules, and a correction workflow, so the records can be trusted for payroll.

**Database tables** (new)

| Table | Key columns |
| --- | --- |
| users | id, employee\_id (FK), username, password\_hash, role (employee, manager, hr\_admin), active |
| departments | id, name, manager\_id (FK to employees) |
| shifts | id, name, start\_time, end\_time, grace\_minutes, working\_days |
| employee\_shifts | employee\_id, shift\_id, from\_date, to\_date |
| holidays | id, holiday\_date, name |
| attendance\_corrections | id, record\_id (FK), requested\_check\_in, requested\_check\_out, reason, status (pending, approved, rejected), requested\_by, reviewed\_by, reviewed\_at |

Change to existing tables: `attendance_records.status` gains absent, early\_leave and holiday, computed from the employee's shift.

**Endpoints** (new)

| Method | Path | Who | Purpose |
| --- | --- | --- | --- |
| POST | /api/auth/login | Any | Returns a token |
| POST | /api/auth/logout | Any | End session |
| GET | /api/me | Any | Current user and role |
| GET, POST | /api/shifts | HR | List, create shifts |
| PUT, DELETE | /api/shifts/{id} | HR | Edit, remove a shift |
| PUT | /api/employees/{id}/shift | HR | Assign a shift |
| GET, POST | /api/holidays | HR | List, add holidays |
| DELETE | /api/holidays/{id} | HR | Remove a holiday |
| GET | /api/attendance/me?month= | Employee | My records |
| POST | /api/corrections | Employee | Ask to fix a record |
| GET | /api/corrections?status= | Manager, HR | Review queue |
| PATCH | /api/corrections/{id} | Manager, HR | Approve or reject |

**Done when**: late and absent are computed from each person's shift, and every record change by a person goes through an approved correction.

## Phase 3: Leave and approvals

Phase 3 lets employees request leave and managers approve it, so an approved leave day shows as on leave instead of absent.

**Database tables** (new)

| Table | Key columns |
| --- | --- |
| leave\_types | id, name (annual, sick, unpaid), days\_per\_year, paid |
| leave\_balances | employee\_id, leave\_type\_id, year, allocated, used. Unique on all three keys |
| leave\_requests | id, employee\_id, leave\_type\_id, from\_date, to\_date, days, reason, status (pending, approved, rejected, cancelled), approver\_id, decided\_at, decision\_note |

**Endpoints** (new)

| Method | Path | Who | Purpose |
| --- | --- | --- | --- |
| GET, POST | /api/leave-types | HR | List, create leave types |
| POST | /api/leave-requests | Employee | Request leave |
| GET | /api/leave-requests/me | Employee | My requests |
| GET | /api/leave-requests?status=&department= | Manager, HR | Approval queue |
| PATCH | /api/leave-requests/{id} | Manager, HR | Approve or reject with a note |
| DELETE | /api/leave-requests/{id} | Employee | Cancel while pending |
| GET | /api/leave-balances/me | Employee | Days left per type |
| PUT | /api/leave-balances | HR | Set yearly allowance |

**Rules**: a request cannot overlap another approved leave, cannot exceed the balance (unless unpaid), and skips holidays and non-working days when counting days.

**Done when**: an approved leave removes the absent flag and reduces the balance.

## Phase 4: Reports, dashboard and notifications

Phase 4 turns raw records into monthly reports for payroll, a live dashboard for HR, and alerts for missed check-outs.

**Database tables** (new)

| Table | Key columns |
| --- | --- |
| daily\_summary | work\_date, employee\_id, status, worked\_minutes, late\_minutes, overtime\_minutes. Filled by a nightly job |
| notifications | id, user\_id, type, message, read\_at, created\_at |

**Background jobs**

- Nightly close: marks employees with no record as absent (or on leave or holiday) and fills `daily_summary`.
- Missed check-out reminder: notifies employees who checked in but did not check out.

**Endpoints** (new)

| Method | Path | Who | Purpose |
| --- | --- | --- | --- |
| GET | /api/dashboard/today | HR | Counts of present, late, absent, on leave |
| GET | /api/reports/monthly?month=&department= | HR, Manager | Monthly table as JSON |
| GET | /api/reports/monthly.xlsx | HR | Same report as an Excel file |
| GET | /api/reports/employee/{id}?from=&to= | HR, Manager | One person over a date range |
| GET | /api/notifications | Any | My notifications |
| PATCH | /api/notifications/{id}/read | Any | Mark as read |

**Done when**: HR can download a monthly Excel report for all 40 employees that payroll accepts without manual fixes.

## Phase 5: Hardening and deployment

Phase 5 makes the system safe to rely on: it blocks photo spoofing, records who changed what, and moves to a production setup.

**Database tables** (new)

| Table | Key columns |
| --- | --- |
| devices | id, name, location, api\_key\_hash, active. One row per kiosk |
| audit\_log | id, actor\_id, action, entity, entity\_id, before (json), after (json), created\_at |

Change to existing tables: `employees` gains `pin_hash` for the fallback check-in.

**Endpoints** (new)

| Method | Path | Who | Purpose |
| --- | --- | --- | --- |
| POST | /api/attendance/fallback | Employee | Check in with PIN when the face is not recognized |
| GET, POST | /api/devices | HR | List, register kiosks |
| DELETE | /api/devices/{id} | HR | Disable a kiosk |
| GET | /api/audit-log?entity=&from= | HR | Who changed what |

**Work items**

- **Liveness check**: blink or head-turn challenge, or an infrared camera, so a printed photo fails.
- **PostgreSQL**: migrate from the demo database with Alembic migrations.
- **Deployment**: HTTPS through Caddy or nginx, kiosk requests signed with the device key, rate limiting on `/api/attendance/*`.
- **Backups**: daily database backup, with a restore test.
- **Tuning**: run a week with all 40 staff, review `scan_logs`, and set the threshold from the false accepts and rejects.

**Done when**: a printed photo is rejected, a restore from backup works, and every admin change appears in the audit log.

## Business rules, edge cases, security and privacy

Decide these rules before Phase 2, because they change how records are computed.

**Rules and edge cases**

| Case | Suggested rule |
| --- | --- |
| Several clicks in a day | One check-in per day; a later check-out replaces an earlier one |
| Minimum gap | Check-out is refused less than 60 seconds after check-in |
| Two faces in the frame | Use the largest face only |
| Unknown face | Log it in `scan_logs`, record nothing |
| Night shift | Work date is the date the shift started |
| Forgot to check out | Flag the record; employee requests a correction |
| Face not recognized (mask, injury) | Fallback PIN, or manual entry by HR with an audit entry |
| Lookalikes | Raise the threshold and review `scan_logs` for close scores |
| Check-out without a check-in | Refused with a message; the employee asks for a correction |
| Time source | Server clock only; any time sent by the browser is ignored |

**Security and privacy**

- Store embeddings, not photos, and delete them when an employee leaves.
- Get written consent from each employee before enrollment, and say how long data is kept.
- Serve everything over HTTPS; the camera does not work without it except on localhost.
- Enforce roles on every endpoint: employees see only their own data, managers only their department.
- Hash passwords and PINs; never log embeddings or tokens.
- Keep the server and database in a private network, with daily backups.


#    Project Folder Structure


attendance/
│
├── backend/                   # FastAPI Server
│   ├── app/
│   │   ├── api/               # API Routers (Endpoints grouped by phase)
│   │   │   ├──v1/
│   │   │   │   ├── auth.py        # Phase 2: Login/Logout/Me
│   │   │   │   ├── employees.py   # Phase 1 & 2: Employee CRUD & Enrollment
│   │   │   │   ├── attendance.py  # Phase 1, 2, 5: Check-in, check-out, fallback
│   │   │   │   ├── shifts.py      # Phase 2: Shift management & assignments
│   │   │   │   ├── holidays.py    # Phase 2: Holiday calendar
│   │   │   │   ├── corrections.py # Phase 2: Attendance correction requests
│   │   │   │   ├── leave.py       # Phase 3: Leave types, requests, balances
│   │   │   │   ├── reports.py     # Phase 4: Monthly summaries, Excel export
│   │   │   │   ├── devices.py     # Phase 5: Kiosks management
│   │   │   │   └── audit.py       # Phase 5: Audit logs
│   │   │   └── deps.py        # Dependencies (Authentication, Roles, DB session)
│   │   │
│   │   ├── core/              # Config, Security, and Database setup
│   │   │   ├── config.py      # Environment variables & settings
│   │   │   ├── database.py    # SQLAlchemy session setup
│   │   │   └── security.py    # Password hashing, JWT tokens
│   │   │
│   │   ├── schemas/            # SQLAlchemy Database Models (Tables)
│   │   │   ├── employee.py    # employees, face_templates
│   │   │   ├── attendance.py  # attendance_records, scan_logs, daily_summary
│   │   │   ├── organization.py# users, departments, shifts, employee_shifts, holidays
│   │   │   ├── workflow.py    # attendance_corrections, leave_*, notifications
│   │   │   └── system.py      # devices, audit_log
│   │   │
│   │   ├── models/           # Pydantic schemas for request/response validation
│   │   │   ├── employee.py
│   │   │   ├── attendance.py
│   │   │   ├── leave.py
│   │   │   └── reports.py
│   │   │
│   │   ├── services/          # Core Business Logic & Machine Learning
│   │   │   ├── face_recognition.py # OpenCV YuNet + SFace alignment & cosine matching
│   │   │   ├── attendance_rules.py # Validation logic (grace periods, 1-min gaps, etc.)
│   │   │   └── reports_generator.py# Excel report compilation (Phase 4)
│   │   │
│   │   ├── ml_models/         # Pre-trained model weights (OpenCV)
│   │   │   ├── face_detection_yunet...onnx
│   │   │   └── face_recognition_sface...onnx
│   │   │
│   │   ├── alembic/           # Database migrations (Phase 5 transition)
│   │   │   └── versions/
│   │   │
│   │   └── main.py            # FastAPI app initialization
│   │
│   ├── tests/                 # Backend automated tests
│   ├── requirements.txt       # Python dependencies (fastapi, opencv-python, etc.)
│   └── Dockerfile             # Container setup for production deployment
│
├── frontend/                  # Browser Front-End (HTML/JS or SPA framework)
│   ├── public/                # Static assets
│   ├── src/
│   │   ├── components/        # Reusable UI parts (Camera capture, Navbar)
│   │   ├── pages/             
│   │   │   ├── ScanKiosk.jsx  # Employee camera scan page (Check-in/Out)
│   │   │   ├── EmployeeDashboard.jsx # Self-service (Records, leave, corrections)
│   │   │   ├── ManagerPortal.jsx     # Approvals queue
│   │   │   └── AdminPortal.jsx       # Enrollment, shifts, reports, Excel download
│   │   ├── services/          # API client (Axios fetch wrappers)
│   │   └── App.jsx
│   └── package.json
│
├── backups/                   # Automated database backups storage (Phase 5)
├── Caddyfile / Nginx          # Reverse proxy configuration for HTTPS (Phase 5)
└── README.md