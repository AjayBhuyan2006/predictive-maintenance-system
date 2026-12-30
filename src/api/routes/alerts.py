from fastapi import APIRouter, Depends, Query

from database.repositories import alerts

from ..dependencies import DbId, get_session, operator, paging, viewer
from ..schemas.alert import AlertResponse, AlertStatus, AlertStatusUpdate
from ..schemas.common import Page, error_responses
from ..schemas.prediction import RiskLevel
from ..services import alert_service

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=Page[AlertResponse], summary="List alerts",
            responses=error_responses(401, 422, 503), dependencies=[Depends(viewer)])
def list_alerts(status: AlertStatus | None = None, severity: RiskLevel | None = None,
                machine_id: int | None = Query(None, ge=1, le=2_147_483_647), page=Depends(paging),
                session=Depends(get_session)):
    return alerts.search(session, status=status, severity=severity, machine_id=machine_id, **page)


@router.get("/{alert_id}", response_model=AlertResponse, summary="Get an alert",
            responses=error_responses(401, 404, 422, 503), dependencies=[Depends(viewer)])
def get_alert(alert_id: DbId, session=Depends(get_session)):
    return alert_service.require(session, alert_id)


@router.patch("/{alert_id}/status", response_model=AlertResponse, summary="Acknowledge or resolve an alert",
              responses=error_responses(401, 403, 404, 409, 422, 503))
def update_status(alert_id: DbId, body: AlertStatusUpdate, user=Depends(operator), session=Depends(get_session)):
    """Allowed: open → acknowledged → resolved, or open → resolved. Resolved is final."""
    return alert_service.change_status(session, alert_id, body.status, user.id)
