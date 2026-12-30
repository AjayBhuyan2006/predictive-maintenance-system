"""
Application entry point. From the project root:

    uvicorn api.main:app --app-dir src
"""

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, InterfaceError, OperationalError, ProgrammingError
from starlette.exceptions import HTTPException as StarletteHTTPException

from database.session import build_engine, build_session_factory
from ml import InputValidationError

from . import API_VERSION
from .core.config import Settings
from .core.logging import configure_logging
from .core.rate_limit import FailedLoginLimiter
from .dependencies import DatabaseNotConfiguredError, ModelUnavailableError, load_configured_model
from .routes import alerts, auth, health, machines, predictions, readings
from .services.errors import ConflictError, NotFoundError

logger = logging.getLogger("api")

_HTTP_CODES = {401: "not_authenticated", 403: "forbidden", 404: "not_found", 429: "too_many_attempts", 405: "method_not_allowed", 503: "service_unavailable"}


def _error(status, code, message, details=(), headers=None):
    return JSONResponse({"error": {"code": code, "message": message, "details": list(details)}},
                        status_code=status, headers=headers)


def _register_error_handlers(app):
    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, error):
        # Field and reason only: the submitted values and internal context are not echoed back.
        details = [{"field": ".".join(str(p) for p in e["loc"][1:]) or None, "message": e["msg"]} for e in error.errors()]
        return _error(422, "validation_error", "The request is not valid.", details)

    @app.exception_handler(InputValidationError)
    async def rejected_by_engine(request, error):
        return _error(422, "validation_error", "The request is not valid.",
                      [{"field": None, "message": m.removeprefix("Row 0: ")} for m in error.errors])

    @app.exception_handler(ModelUnavailableError)
    async def model_unavailable(request, error):
        return _error(503, "model_unavailable", "The prediction model is not available.")

    @app.exception_handler(NotFoundError)
    async def not_found(request, error):
        return _error(404, "not_found", str(error))

    @app.exception_handler(ConflictError)
    async def conflict(request, error):
        return _error(409, "conflict", str(error))

    @app.exception_handler(IntegrityError)
    async def integrity(request, error):
        logger.warning("Integrity error: %s", getattr(getattr(error.orig, "diag", None), "constraint_name", None))
        return _error(409, "conflict", "The request conflicts with existing data (for example a duplicate machine code).")

    async def database_unavailable(request, error):
        logger.error("Database error on %s: %s", request.url.path, type(error.orig if hasattr(error, "orig") else error).__name__)
        return _error(503, "database_unavailable", "The database is not available.")

    # ProgrammingError covers missing tables, i.e. migrations that have not been run.
    for kind in (OperationalError, InterfaceError, ProgrammingError, DatabaseNotConfiguredError):
        app.add_exception_handler(kind, database_unavailable)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request, error):
        return _error(error.status_code, _HTTP_CODES.get(error.status_code, "http_error"), error.detail,
                      headers=error.headers)


def create_app(settings=None):
    settings = settings or Settings.from_env()
    configure_logging(settings.log_level)

    engine = build_engine(settings.database_url) if settings.database_url else None
    if engine is None:
        logger.warning("PM_DATABASE_URL is not set; only /health will work")

    @asynccontextmanager
    async def lifespan(app):
        try:
            model = load_configured_model(settings.model_dir)
            logger.info("Started (%s) with model %s", settings.environment, model.version)
        except ModelUnavailableError:
            logger.error("Started (%s) WITHOUT a model; prediction requests will return 503", settings.environment)
        yield
        if engine is not None:
            engine.dispose()

    app = FastAPI(
        title="Predictive Maintenance API",
        version=API_VERSION,
        description="Failure predictions for machine sensor readings. Outputs are decision-support signals; "
                    "the score is not a calibrated probability. All endpoints except /health and /auth/register need a login (Authorize button).",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.login_limiter = FailedLoginLimiter()
    app.state.register_limiter = FailedLoginLimiter(max_failures=10, window_seconds=3600)
    app.state.session_factory = build_session_factory(engine) if engine is not None else None

    _register_error_handlers(app)

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        request_id = uuid.uuid4().hex
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("Unhandled error (request %s)", request_id)
            response = _error(500, "internal_error", "An unexpected error occurred.")
        response.headers["X-Request-ID"] = request_id
        logger.info("%s %s -> %d in %.1f ms (request %s)", request.method, request.url.path,
                    response.status_code, (time.perf_counter() - started) * 1000, request_id)
        return response

    if settings.cors_origins:       # added last, so it also covers error responses
        app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins),
                           allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Content-Type", "Authorization"],
                           expose_headers=["Location", "X-Request-ID"])

    app.include_router(health.router, prefix="/api/v1")
    for module in (auth, predictions, machines, readings, alerts):
        app.include_router(module.router, prefix="/api/v1")
    return app


app = create_app()
