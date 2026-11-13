from collections.abc import Callable
from functools import wraps
from typing import TypeVar

from fastapi import HTTPException, status

from app.services.attendance_service import AttendanceError
from app.services.enrollment_service import EnrollmentError
from app.services.leave_service import LeaveError
from app.services.settings_service import SettingError

T = TypeVar("T")


def service_errors(function: Callable[..., T]) -> Callable[..., T]:
    """Translate domain validation failures into stable HTTP 400 responses."""
    @wraps(function)
    def wrapped(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except (AttendanceError, EnrollmentError, LeaveError, SettingError) as exc:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    return wrapped


def not_found(detail: str = "Resource not found.") -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail)
