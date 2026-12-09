"""Assemble the application."""

import json
import logging
import os
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from pulse_api import alerts, auth, overview
from pulse_api.alert_store import AlertStore, AlertStoreBusy, AlertStoreUnavailable
from pulse_api.config import Settings
from pulse_api.db import Database

_LOG = logging.getLogger("pulse_api")


def create_app(settings: Settings) -> FastAPI:
    """Build the API for the given settings."""
    database = Database(settings.database_url, settings.pool_max_size)
    alert_store = AlertStore(settings.mongo_urls)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        """Open the pool for the life of the application."""
        database.open()
        try:
            yield
        finally:
            database.close()
            alert_store.close()

    app = FastAPI(
        title="Audience Pulse",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.database = database
    app.state.settings = settings
    app.state.alerts = alert_store
    app.include_router(auth.router)
    app.include_router(overview.router)
    app.include_router(alerts.router)

    @app.get("/api/v1/health")
    def health() -> dict[str, str]:
        """Tell that the process is up (it does not check the database)."""
        return {"status": "ok"}

    @app.middleware("http")
    async def log_and_forbid_caching(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """One JSON line per request, without bodies or headers; answers are never cached."""
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["Cache-Control"] = "no-store"
            return response
        finally:
            _LOG.info(
                json.dumps(
                    {
                        "method": request.method,
                        "path": request.url.path,
                        "status": status,
                        "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                    }
                )
            )

    @app.exception_handler(psycopg.OperationalError)
    def database_unavailable(_: Request, error: psycopg.OperationalError) -> JSONResponse:
        """Say the data is unavailable, and nothing about why."""
        _LOG.error(json.dumps({"event": "database_unavailable", "error": type(error).__name__}))
        return JSONResponse({"detail": "data_unavailable"}, status_code=503)

    @app.exception_handler(AlertStoreUnavailable)
    def alerts_unavailable(_: Request, error: AlertStoreUnavailable) -> JSONResponse:
        """Only alerts depend on MongoDB; the cause is logged where it happened."""
        word = "alerts_busy" if isinstance(error, AlertStoreBusy) else "alerts_unavailable"
        return JSONResponse({"detail": word}, status_code=503)

    @app.exception_handler(RequestValidationError)
    def invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
        """Say what is wrong without repeating what was sent, which may be a password."""
        details = [{"loc": list(e["loc"]), "type": e["type"]} for e in error.errors()]
        return JSONResponse({"detail": details}, status_code=422)

    return app


def app_from_env() -> FastAPI:
    """Entry point for `uvicorn --factory pulse_api.main:app_from_env`."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    return create_app(Settings.from_env(os.environ))
