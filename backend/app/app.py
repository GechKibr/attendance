from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers.routers import app_router
from app.core.config import settings
app = FastAPI(title = settings.title)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in settings.allowed_origins.split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(app_router)