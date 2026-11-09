from fastapi import APIRouter

from app.routers import attendance, auth, employees,shifts,corrections,holidays

app_router = APIRouter()
app_router.include_router(auth.router)
app_router.include_router(employees.router)
app_router.include_router(attendance.router)
app_router.include_router(shifts.router)
app_router.include_router(corrections.router)
app_router.include_router(holidays.router)



