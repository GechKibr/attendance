"""Plain data used by your seed script / first Alembic data migration."""

DEFAULT_SETTINGS = {
    "face.match_threshold": (
        0.363,
        "Minimum SFace cosine similarity to accept a match (OpenCV default; tune on real data)",
    ),
    "face.match_margin": (
        0.05,
        "Best score must beat 2nd-best employee by this margin",
    ),
    "face.liveness_enabled": (
        False,
        "Require a liveness check (needs a LivenessChecker plugged into recognition_service)",
    ),
    "face.liveness_threshold": (
        0.80,
        "Minimum liveness score when liveness is enabled",
    ),
    "face.min_quality": (
        0.60,
        "Minimum face-quality score (0-1, see face_quality.py) for scan and enrollment",
    ),
    "face.confirm_frames": (
        3,
        "Consecutive frames that must agree on the same employee",
    ),
    "face.enroll_min_templates": (
        3,
        "Minimum templates required to submit/approve an enrollment",
    ),
    "face.enroll_target_templates": (
        5,
        "Number of best frames kept from a guided capture",
    ),
    "face.enroll_max_templates": (10, "Maximum ACTIVE templates per employee"),
    "face.enroll_duplicate_similarity": (
        0.98,
        "Skip a new template this similar to an existing one",
    ),
    "scan.cooldown_seconds": (
        120,
        "Ignore repeat scans from the same employee within this window",
    ),
    "retention.scan_log_days": (180, "Delete scan_logs older than this"),
    "retention.snapshot_days": (30, "Delete punch snapshots after this many days"),
    "retention.heartbeat_days": (30, "Delete device heartbeats after this many days"),
    "attendance.half_day_minutes": (
        240,
        "Worked minutes below this => half_day (a shift's min_full_day_minutes overrides it)",
    ),
    # --- Two-session schedule (times in HH:MM, Africa/Addis_Ababa / org timezone) ---
    # Ethiopian clock note: 02:30 wall clock = 08:30 standard time (Ethiopian clock adds 6 hours)
    # The values below are in STANDARD (Gregorian) wall-clock time as stored in the database.
    "attendance.morning_start": (
        "08:30",
        "Morning session start time (HH:MM in org timezone, standard clock)",
    ),
    "attendance.morning_end": (
        "12:00",
        "Morning session end time (HH:MM in org timezone, standard clock)",
    ),
    "attendance.afternoon_start": (
        "13:30",
        "Afternoon session start time (HH:MM in org timezone, standard clock)",
    ),
    "attendance.afternoon_end": (
        "17:30",
        "Afternoon session end time (HH:MM in org timezone, standard clock)",
    ),
    "attendance.grace_minutes": (
        15,
        "Minutes after session start before a check-in counts as late",
    ),
    "attendance.lunch_break_minutes": (
        90,
        "Lunch break duration excluded from total worked minutes",
    ),
}

DEFAULT_PERMISSIONS = [
    ("employee", "read"),
    ("employee", "manage"),
    ("face", "enroll"),
    ("attendance", "read"),
    ("attendance", "write"),
    ("correction", "request"),
    ("correction", "read"),
    ("correction", "review"),
    ("certificate", "manage"),
    ("certificate", "read"),
    ("leave", "request"),
    ("leave", "review"),
    ("shift", "read"),
    ("shift", "write"),
    ("device", "manage"),
    ("report", "read"),
    ("report", "export"),
    ("settings", "read"),
    ("settings", "manage"),
    ("audit", "read"),
    ("position", "manage"),
    ("position", "read"),
    ("department", "read"),
    ("department", "manage"),
]

DEFAULT_ROLES = {
    "system_admin": "*",  # every permission
    "hr_admin": [
        "employee:*",
        "face:*",
        "attendance:*",
        "correction:review",
        "leave:review",
        "shift:*",
        "report:*",
    ],
    "manager": [
        "employee:read",
        "attendance:read",
        "correction:review",
        "leave:review",
        "report:read",
    ],
    "employee": ["correction:request", "leave:request"],
}

DEFAULT_LEAVE_TYPES = [
    # code, name, paid, hourly, allowance
    ("ANNUAL", "Annual Leave", True, False, 16),
    ("SICK", "Sick Leave", True, False, None),
    ("UNPAID", "Unpaid Leave", False, False, None),
    ("PERM", "Short Permission", True, True, None),
]
