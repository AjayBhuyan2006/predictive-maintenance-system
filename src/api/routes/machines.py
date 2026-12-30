"""Machines, and the readings and predictions that belong to them."""

from fastapi import APIRouter, Depends, Query, Request, Response

from database.repositories import machines, predictions, readings

from ..dependencies import DbId, admin, get_model, get_session, operator, paging, period, viewer
from ..schemas.common import Page, error_responses
from ..schemas.machine import MachineInput, MachineResponse, MachineStatus, MachineType
from ..schemas.prediction import PredictionResponse, RiskLevel
from ..schemas.reading import ReadingInput, ReadingResponse, ReadingResult
from ..services import machine_service, prediction_service

router = APIRouter(prefix="/machines", tags=["machines"])
WRITE_ERRORS = error_responses(401, 403, 404, 409, 422, 503)
READ_ERRORS = error_responses(401, 404, 422, 503)


@router.post("", status_code=201, response_model=MachineResponse, summary="Register a machine (admin)",
             responses=error_responses(401, 403, 409, 422, 503), dependencies=[Depends(admin)])
def create_machine(body: MachineInput, response: Response, session=Depends(get_session)):
    machine = machine_service.create(session, body)
    response.headers["Location"] = f"/api/v1/machines/{machine.id}"
    return machine


@router.get("", response_model=Page[MachineResponse], summary="List machines",
            responses=error_responses(401, 422, 503), dependencies=[Depends(viewer)])
def list_machines(status: MachineStatus | None = None, machine_type: MachineType | None = None,
                  include_deleted: bool = Query(False), page=Depends(paging), session=Depends(get_session)):
    return machines.search(session, status=status, machine_type=machine_type, include_deleted=include_deleted, **page)


@router.get("/{machine_id}", response_model=MachineResponse, summary="Get a machine",
            responses=READ_ERRORS, dependencies=[Depends(viewer)])
def get_machine(machine_id: DbId, session=Depends(get_session)):
    return machine_service.require(session, machine_id)


@router.put("/{machine_id}", response_model=MachineResponse, summary="Replace a machine's details (admin)",
            responses=WRITE_ERRORS, dependencies=[Depends(admin)])
def update_machine(machine_id: DbId, body: MachineInput, session=Depends(get_session)):
    return machine_service.update(session, machine_id, body)


@router.delete("/{machine_id}", status_code=204, summary="Retire a machine (soft delete, admin)",
               responses=WRITE_ERRORS, dependencies=[Depends(admin)])
def delete_machine(machine_id: DbId, session=Depends(get_session)):
    """The machine is marked retired and hidden. Readings, predictions and alerts are kept."""
    machine_service.soft_delete(session, machine_id)


@router.post("/{machine_id}/readings", status_code=201, response_model=ReadingResult, tags=["readings"],
             summary="Submit a sensor reading", responses=WRITE_ERRORS, dependencies=[Depends(operator)])
def create_reading(machine_id: DbId, body: ReadingInput, request: Request, response: Response,
                   model=Depends(get_model), session=Depends(get_session)):
    """
    Stores the reading, predicts, stores the prediction and raises or updates an alert, in one transaction.
    If any step fails nothing is saved. Submitting the same reading twice stores it twice.
    """
    result = prediction_service.record_reading(session, machine_id, body, model,
                                               request.app.state.settings.alert_min_risk_level)
    response.headers["Location"] = f"/api/v1/readings/{result['reading'].id}"
    return result


@router.get("/{machine_id}/readings", response_model=Page[ReadingResponse], tags=["readings"],
            summary="A machine's readings", responses=READ_ERRORS, dependencies=[Depends(viewer)])
def list_readings(machine_id: DbId, page=Depends(paging), dates=Depends(period), session=Depends(get_session)):
    """Newest first, filtered on `recorded_at`. Also works for retired machines."""
    machine_service.require(session, machine_id, include_deleted=True)
    return readings.search(session, machine_id, **page, **dates)


@router.get("/{machine_id}/predictions", response_model=Page[PredictionResponse], tags=["predictions"],
            summary="A machine's prediction history", responses=READ_ERRORS, dependencies=[Depends(viewer)])
def list_machine_predictions(machine_id: DbId, risk_level: RiskLevel | None = None, page=Depends(paging),
                             dates=Depends(period), session=Depends(get_session)):
    """Newest first. Also works for retired machines."""
    machine_service.require(session, machine_id, include_deleted=True)
    return predictions.search(session, machine_id=machine_id, risk_level=risk_level, **page, **dates)
