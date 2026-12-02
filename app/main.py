from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.routers import (
    admin, ai, auth, bookings, flights, hotels, payments, reviews, rooms, search, users,
)

app = FastAPI(
    title=f"{settings.APP_NAME} — Hotel Booking API",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.CORS_ORIGINS.split(",")],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Все API маршруты начинаются с /api
for router in (auth, users, hotels, rooms, search, bookings, flights, payments, reviews, admin, ai):
    app.include_router(router.router, prefix="/api")


@app.get("/api/health", tags=["System"])
def health():
    return {"status": "ok"}


# Фронтенд (папка frontend/) отдаётся по адресу "/"
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
