"""FastAPI dependencies: model, database session, authentication, paging and date filters."""

import logging
from typing import Annotated

from fastapi import Depends, HTTPException, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import AwareDatetime

from database.models import ROLES
from database.repositories import users
from database.security import DUMMY_HASH, verify_password
from ml import load_model

logger = logging.getLogger("api.model")
_basic = HTTPBasic(auto_error=False, description="Email address as username. Use HTTPS outside your own computer.")

DbId = Annotated[int, Path(ge=1, le=2_147_483_647)]


class ModelUnavailableError(RuntimeError):
    """The model could not be loaded. The cause is logged, never sent to the client."""


class DatabaseNotConfiguredError(RuntimeError):
    pass


def load_configured_model(model_dir):
    """Load (the engine caches successful loads, so a failed load is retried on the next call)."""
    try:
        return load_model(model_dir)
    except Exception as error:
        logger.exception("Model loading failed")
        raise ModelUnavailableError from error


def get_model(request: Request):
    return load_configured_model(request.app.state.settings.model_dir)


def get_session(request: Request):
    factory = request.app.state.session_factory
    if factory is None:
        raise DatabaseNotConfiguredError
    with factory() as session:          # closing rolls back anything not committed
        yield session


def require_role(minimum):
    """Authenticate with HTTP Basic and require at least this role."""
    def dependency(request: Request, credentials: HTTPBasicCredentials | None = Depends(_basic),
                   session=Depends(get_session)):
        challenge = {"WWW-Authenticate": "Basic"}
        if credentials is None or "\x00" in credentials.username:
            raise HTTPException(401, "Valid credentials are required.", headers=challenge)
        limiter = request.app.state.login_limiter
        key = (request.client.host if request.client else "", credentials.username.strip().lower()[:254])
        wait = limiter.retry_after(key)
        if wait:
            raise HTTPException(429, f"Too many failed logins. Try again in {wait} seconds.", headers={"Retry-After": str(wait)})
        user = users.get_by_email(session, credentials.username)
        if not verify_password(credentials.password, user.password_hash if user else DUMMY_HASH) or user is None:
            limiter.record_failure(key)
            logger.warning("Failed login from %s", key[0])
            raise HTTPException(401, "Valid credentials are required.", headers=challenge)
        if ROLES.index(user.role) < ROLES.index(minimum):
            raise HTTPException(403, "Your role does not allow this action.")
        return user
    return dependency


viewer, operator, admin = require_role("viewer"), require_role("operator"), require_role("admin")


def paging(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0, le=1_000_000_000)):
    return {"limit": limit, "offset": offset}


def period(start: AwareDatetime | None = Query(None, alias="from", description="Inclusive, with time zone, e.g. 2026-12-01T00:00:00Z"),
           end: AwareDatetime | None = Query(None, alias="to", description="Inclusive, with time zone")):
    if start and end and start > end:
        raise RequestValidationError([{"loc": ("query", "from"), "msg": "'from' must not be after 'to'", "type": "value_error"}])
    return {"start": start, "end": end}
