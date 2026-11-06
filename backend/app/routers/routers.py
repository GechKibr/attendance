from fastapi import APIRouter

from . import attendance, employees, health

app_router = APIRouter()
app_router.include_router(health.router)
app_router.include_router(employees.router)
app_router.include_router(attendance.router)
