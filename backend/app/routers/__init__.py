from fastapi import APIRouter

from app.routers import (
    access_control,
    attendance,
    auth,
    employees,
    shifts,
    corrections,
    departments,
    holidays,
    positions,
)

app_router = APIRouter(prefix='/api/v1')
app_router.include_router(auth.router)
app_router.include_router(employees.router)
app_router.include_router(attendance.router)
app_router.include_router(shifts.router)
app_router.include_router(corrections.router)
app_router.include_router(holidays.router)
app_router.include_router(departments.router)
app_router.include_router(positions.router)
app_router.include_router(access_control.router)



