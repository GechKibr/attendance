from fastapi import APIRouter

from app.api.v1 import (
    access_control,
    attendance,
    audit,
    auth,
    certificates,
    devices,
    employees,
    enrollment,
    leave,
    notifications,
    reports,
    settings,
    shifts,
)

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(access_control.router)
router.include_router(employees.router)
router.include_router(enrollment.router)
router.include_router(attendance.router)
router.include_router(leave.router)
router.include_router(shifts.router)
router.include_router(devices.router)
router.include_router(reports.router)
router.include_router(notifications.router)
router.include_router(settings.router)
router.include_router(audit.router)
router.include_router(certificates.router)
