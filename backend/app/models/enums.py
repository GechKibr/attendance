import enum


class Sex(str, enum.Enum):
    MALE = "male"
    FEMALE = "female"


class EventType(str, enum.Enum):
    CHECK_IN = "check_in"
    CHECK_OUT = "check_out"


class EventSource(str, enum.Enum):
    FACE = "face"
    MANUAL = "manual"  # entered by HR/admin
    PIN = "pin"  # fallback when the camera/face fails
    QR = "qr"  # fallback
    CORRECTION = "correction"  # produced by an approved correction


class ScanResult(str, enum.Enum):
    SUCCESS = "success"
    NO_FACE = "no_face"
    LOW_QUALITY = "low_quality"  # blurry / small / bad pose
    LIVENESS_FAILED = "liveness_failed"  # photo/video spoof suspected
    UNKNOWN_FACE = "unknown_face"  # best score below threshold
    AMBIGUOUS_MATCH = "ambiguous_match"  # best vs 2nd-best margin too small
    DUPLICATE = "duplicate"  # inside cooldown window
    INACTIVE_EMPLOYEE = "inactive_employee"
    ERROR = "error"


class SessionType(str, enum.Enum):
    MORNING = "morning"
    AFTERNOON = "afternoon"


class RecordStatus(str, enum.Enum):
    ON_TIME = "on_time"
    LATE = "late"
    INCOMPLETE = "incomplete"  # check-in without check-out
    HALF_DAY = "half_day"
    ABSENT = "absent"
    ON_LEAVE = "on_leave"
    HOLIDAY = "holiday"
    DAY_OFF = "day_off"


class CorrectionStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class LeaveStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class EnrollmentStatus(str, enum.Enum):
    IN_PROGRESS = "in_progress"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"


class ConsentType(str, enum.Enum):
    BIOMETRIC_FACE = "biometric_face"
    PUNCH_SNAPSHOT = "punch_snapshot"
