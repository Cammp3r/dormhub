"""FastAPI-застосунок: підключення модулів, обробка помилок, перевірки готовності."""
import logging
from contextlib import asynccontextmanager

import psycopg2
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import migrate
from backend import database as db
from backend.config import settings
from backend.modules import (
    admin,
    applications,
    auth,
    catalog,
    chat,
    community,
    dashboard,
    living,
    maintenance,
    me,
    media,
    safety,
    staff_housing,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("gurtom.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        db.init_pool()
        migrate.run()
        db.check_connection()
    except psycopg2.Error as error:
        logger.exception("API startup database check failed")
        raise RuntimeError("API cannot start because PostgreSQL is unavailable") from error
    yield
    db.close_pool()


app = FastAPI(
    title=f"{settings.app_name} API",
    version="2.0.0",
    description="REST API застосунку для життя в студентських гуртожитках і резиденціях.",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, error: ValueError):
    return JSONResponse(status_code=422, content={"detail": str(error)})


@app.exception_handler(PermissionError)
async def permission_error_handler(request: Request, error: PermissionError):
    return JSONResponse(status_code=403, content={"detail": str(error)})


PG_ERRORS = {
    "23505": (409, "Такий запис уже існує."),
    "23P01": (409, "Цей час або ресурс уже зайнятий."),
    "23503": (422, "Пов'язаний запис не знайдено або він використовується."),
    "23514": (422, "Дані не пройшли перевірку бази даних."),
    "22P02": (422, "Некоректний формат даних."),
    "22007": (422, "Некоректна дата або час."),
    "22008": (422, "Некоректна дата або час."),
}


@app.exception_handler(psycopg2.Error)
async def database_error_handler(request: Request, error: psycopg2.Error):
    status_code, detail = PG_ERRORS.get(error.pgcode or "", (503, "База даних тимчасово недоступна."))
    if status_code == 503:
        logger.exception("PostgreSQL operation failed")
    else:
        logger.info("PostgreSQL rejected data: %s", error.pgerror)
    return JSONResponse(status_code=status_code, content={"detail": detail})


@app.get("/api/health/live", tags=["health"])
def liveness():
    return {"status": "ok"}


@app.get("/api/health/ready", tags=["health"])
def readiness():
    try:
        db.check_connection()
    except psycopg2.Error:
        logger.exception("Readiness database check failed")
        return JSONResponse(status_code=503, content={"status": "not_ready"})
    return {"status": "ready", "database": "connected"}


for module in (auth, me, media, catalog, applications, staff_housing, maintenance, community,
               chat, living, safety, dashboard, admin):
    app.include_router(module.router)
