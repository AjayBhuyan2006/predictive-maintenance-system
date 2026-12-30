"""Health and model information."""

import json
import logging

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import text

from ml import model_info

from .. import API_VERSION
from ..dependencies import ModelUnavailableError, get_model, load_configured_model, viewer
from ..schemas.common import HealthResponse, ModelInfoResponse, error_responses

router = APIRouter(tags=["health and model"])
logger = logging.getLogger("api.health")


def _database_connected(factory):
    if factory is None:
        return False
    try:
        with factory() as session:
            session.execute(text("SELECT 1 FROM users LIMIT 1"))    # reachable AND migrated
        return True
    except Exception as error:
        logger.warning("Database check failed: %s", type(error).__name__)
        return False


@router.get("/health", response_model=HealthResponse, summary="API, model and database health",
            responses={503: {"model": HealthResponse, "description": "The model or the database is not usable"}})
def health(request: Request, response: Response):
    """200 when the model loads and the database is reachable and migrated; otherwise 503. No login needed."""
    settings = request.app.state.settings
    try:
        version = load_configured_model(settings.model_dir).version
    except ModelUnavailableError:
        version = None
    database = _database_connected(request.app.state.session_factory)
    ok = version is not None and database
    if not ok:
        response.status_code = 503
    return {"status": "ok" if ok else "unavailable", "api_version": API_VERSION, "environment": settings.environment,
            "model_loaded": version is not None, "database_connected": database, "model_version": version}


def _evaluation_status(model_dir, model):
    """
    The metadata is sealed inside the model file at build time. A later test-set confirmation is recorded
    beside it and used only if it names exactly this artifact.
    """
    try:
        record = json.loads((model_dir / "test_confirmation.json").read_text())
        if record["artifact_sha256"] == model.sha256:
            return record["evaluation_status"]
    except (OSError, ValueError, KeyError):
        pass
    return model.metadata["evaluation_status"]


@router.get("/model/info", response_model=ModelInfoResponse, summary="Model version, thresholds, metrics and limitations",
            responses=error_responses(401, 500, 503), dependencies=[Depends(viewer)])
def get_model_info(request: Request, model=Depends(get_model)):
    """Describes the loaded model, including whether it has been confirmed on the held-out test set."""
    return {**model_info(request.app.state.settings.model_dir),
            "evaluation_status": _evaluation_status(request.app.state.settings.model_dir, model), "input_features": model.schema["features"]}
