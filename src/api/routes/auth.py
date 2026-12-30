"""Self-registration. Off unless PM_ALLOW_REGISTRATION=true."""

from fastapi import APIRouter, Depends, HTTPException, Request

from database.repositories import users

from ..dependencies import get_session
from ..schemas.auth import RegisteredUser, RegisterRequest
from ..schemas.common import error_responses
from ..services.errors import ConflictError

router = APIRouter(prefix="/auth", tags=["accounts"])


@router.post("/register", status_code=201, response_model=RegisteredUser, summary="Create a viewer account",
             responses=error_responses(403, 409, 422, 503))
def register(body: RegisterRequest, request: Request, session=Depends(get_session)):
    """No login needed. The account can only read; an administrator grants anything more."""
    if not request.app.state.settings.allow_registration:
        raise HTTPException(403, "Creating accounts is turned off on this server. Ask an administrator.")
    limiter = request.app.state.register_limiter
    client = request.client.host if request.client else ""
    wait = limiter.retry_after(client)
    if wait:
        raise HTTPException(429, f"Too many sign-up attempts. Try again in {wait} seconds.", headers={"Retry-After": str(wait)})
    limiter.record_failure(client)          # every attempt counts towards the limit
    if users.get_by_email(session, body.email):
        raise ConflictError("An account with this email already exists.")
    user = users.add(session, body.name, body.email, body.password, "viewer")
    session.commit()
    return user
