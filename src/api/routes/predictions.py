"""Ad-hoc predictions, explanations and history. Plain `def` routes run in a thread pool."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from database.repositories import predictions

from ..dependencies import get_model, get_session, operator, paging, period, viewer
from ..schemas.common import Page, error_responses
from ..schemas.prediction import (ExplanationRequest, ExplanationResponse, PredictionRequest, PredictionResponse,
                                  RiskLevel)
from ..services import prediction_service as service

router = APIRouter(prefix="/predictions", tags=["predictions"])


@router.get("", response_model=Page[PredictionResponse], summary="Prediction history",
            responses=error_responses(401, 422, 503), dependencies=[Depends(viewer)])
def list_predictions(machine_id: int | None = Query(None, ge=1, le=2_147_483_647), risk_level: RiskLevel | None = None,
                     page=Depends(paging), dates=Depends(period), session=Depends(get_session)):
    """Newest first. `from` and `to` filter on the time the prediction was made."""
    return predictions.search(session, machine_id=machine_id, risk_level=risk_level, **page, **dates)


@router.post("", status_code=201, response_model=PredictionResponse, summary="Predict without a machine (ad hoc)",
             responses=error_responses(401, 403, 422, 500, 503), dependencies=[Depends(operator)])
def create_prediction(body: PredictionRequest, response: Response, model=Depends(get_model), session=Depends(get_session)):
    """
    Score one set of values that is not tied to a machine. The result is stored, the input values are not,
    and no alert is raised. For monitored machines use `POST /machines/{machine_id}/readings`.
    """
    prediction = service.predict_ad_hoc(session, body, model)
    response.headers["Location"] = f"/api/v1/predictions/{prediction.id}"
    return prediction


@router.post("/explain", response_model=ExplanationResponse, summary="Predict and explain (SHAP)",
             responses=error_responses(401, 422, 500, 503), dependencies=[Depends(viewer)])
def explain(body: ExplanationRequest, model=Depends(get_model)):
    """
    Which inputs raised or lowered the score. Contributions describe the model, not the physical cause of a
    failure. The result is not stored.
    """
    try:
        return service.explain(body, model)
    except ImportError:
        raise HTTPException(503, "Explanations are not available on this server.")


@router.get("/{prediction_id}", response_model=PredictionResponse, summary="Get one prediction",
            responses=error_responses(401, 404, 422, 503), dependencies=[Depends(viewer)])
def get_prediction(prediction_id: UUID, session=Depends(get_session)):
    return service.require(session, prediction_id)
