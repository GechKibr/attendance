# Import EVERY model so string relationship() targets resolve and Alembic autogenerate sees all tables.
from app.models.associations import role_permissions, user_roles  # noqa: F401
from app.models.attendance_correction import AttendanceCorrection  # noqa: F401
from app.models.attendance_event import AttendanceEvent  # noqa: F401
from app.models.attendance_record import AttendanceRecord  # noqa: F401
from app.models.attendance_snapshot import AttendanceSnapshot  # noqa: F401
from app.models.audit_log import AuditLog  # noqa: F401
from app.models.auth_session import AuthSession  # noqa: F401
from app.models.certificate import Certificate
from app.models.consent import Consent  # noqa: F401
from app.models.department import Department  # noqa: F401
from app.models.device import Device  # noqa: F401
from app.models.device_heartbeat import DeviceHeartbeat  # noqa: F401
from app.models.employee import Employee  # noqa: F401
from app.models.employee_shift import EmployeeShift  # noqa: F401
from app.models.enrollment_session import EnrollmentSession  # noqa: F401
from app.models.face_template import FaceTemplate  # noqa: F401
from app.models.holiday import Holiday  # noqa: F401
from app.models.leave_request import LeaveRequest  # noqa: F401
from app.models.leave_type import LeaveType  # noqa: F401
from app.models.notification import Notification  # noqa: F401
from app.models.permission import Permission  # noqa: F401
from app.models.position import Position  # noqa: F401
from app.models.role import Role  # noqa: F401
from app.models.scan_log import ScanLog  # noqa: F401
from app.models.shift import Shift  # noqa: F401
from app.models.system_setting import SystemSetting  # noqa: F401
from app.models.user import User  # noqa: F401
