# from contextlib import asynccontextmanager

# from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware
# from sqlalchemy import text

# from app.core.database import engine
# from app.core.config import settings
# from app.api.v1 import router as api_router
# from app.services.face_recognition import face_service


# @asynccontextmanager
# async def lifespan(_: FastAPI):
#     try:
#         with engine.connect() as connection:
#             connection.execute(text("SELECT 1"))

#         face_service.initialize()
#         yield
#     finally:
#         face_service.close()
#         engine.dispose()


# app = FastAPI(title=settings.app_name, lifespan=lifespan)
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=[
#         origin.strip()
#         for origin in settings.cors_origins
#         if origin.strip()
#     ],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )
# app.include_router(api_router)