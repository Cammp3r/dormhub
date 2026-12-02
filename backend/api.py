import logging
from contextlib import asynccontextmanager

import psycopg2
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend import repository
from backend.routes import auth, residents, residencies, rooms, users
from migrate import run as run_migrations


logger = logging.getLogger("dormhub.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        run_migrations()
        repository.check_database_connection()
    except psycopg2.Error as error:
        logger.exception("API startup database check failed")
        raise RuntimeError("API cannot start because PostgreSQL is unavailable") from error
    yield


app = FastAPI(
    title="DormHub API",
    version="1.0.0",
    description="REST API for DormHub desktop client.",
    lifespan=lifespan,
)


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, error: ValueError):
    return JSONResponse(status_code=422, content={"detail": str(error)})


@app.exception_handler(PermissionError)
async def permission_error_handler(request: Request, error: PermissionError):
    return JSONResponse(status_code=403, content={"detail": str(error)})


@app.exception_handler(RuntimeError)
async def runtime_error_handler(request: Request, error: RuntimeError):
    logger.error(
        "DormHub API operation failed",
        exc_info=(type(error), error, error.__traceback__),
    )
    return JSONResponse(
        status_code=503,
        content={"detail": "Backend operation failed. Check API and database logs."},
    )


@app.exception_handler(psycopg2.Error)
async def database_error_handler(request: Request, error: psycopg2.Error):
    logger.exception("PostgreSQL operation failed")
    if error.pgcode == "23505":
        status_code = 409
        detail = "A record with the same unique value already exists."
    elif error.pgcode in {"23503", "23514"}:
        status_code = 422
        detail = "The database rejected the supplied data."
    else:
        status_code = 503
        detail = "PostgreSQL is unavailable or rejected the operation."
    return JSONResponse(status_code=status_code, content={"detail": detail})


@app.get("/health/live", tags=["health"])
def liveness():
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
def readiness():
    try:
        repository.check_database_connection()
    except (RuntimeError, psycopg2.Error) as error:
        logger.exception("Readiness database check failed")
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "detail": "PostgreSQL is unavailable"},
        )
    return {"status": "ready", "database": "connected"}


app.include_router(auth.router)
app.include_router(users.router)
app.include_router(residents.router)
app.include_router(rooms.router)
app.include_router(residencies.router)
