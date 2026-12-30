"""Calls the Phase 6 engine and stores the results. No ML logic lives here."""

import threading
from datetime import datetime, timezone

from database.models import Prediction, SensorReading
from database.repositories import predictions
from ml import explain_prediction, predict_failure

from . import alert_service, machine_service
from .errors import NotFoundError

_explain_lock = threading.Lock()        # the SHAP explainer is shared and cached

VALUE_FIELDS = ("air_temperature_k", "process_temperature_k", "rotational_speed_rpm", "torque_nm", "tool_wear_min")


def decide(features, objective, model):
    result = predict_failure(features, objective=objective, model=model)
    return {"predicted_failure": result["predicted_class"], "failure_probability": result["failure_probability"],
            "risk_level": result["risk_category"], "model_version": result["model_version"],
            "objective": result["objective"], "alert_threshold": result["alert_threshold"],
            "warnings": result["warnings"]}


def predict_ad_hoc(session, request, model):
    prediction = Prediction(**decide(request.features(), request.objective, model))
    session.add(prediction)
    session.commit()
    return prediction


def record_reading(session, machine_id, request, model, min_risk_level):
    """Reading, prediction and alert are saved in ONE transaction: all of them or none."""
    machine = machine_service.require(session, machine_id, for_update=True)
    machine_service.ensure_accepts_readings(machine)
    values = {name: getattr(request, name) for name in VALUE_FIELDS}

    decision = decide({"type": machine.machine_type, **values}, request.objective, model)
    reading = SensorReading(machine_id=machine.id, machine_type=machine.machine_type,
                            recorded_at=request.recorded_at or datetime.now(timezone.utc), **values)
    session.add(reading)
    session.flush()
    prediction = Prediction(machine_id=machine.id, sensor_reading_id=reading.id, **decision)
    session.add(prediction)
    session.flush()
    alert = alert_service.evaluate(session, prediction, machine, min_risk_level)
    session.commit()
    session.refresh(reading)
    session.refresh(prediction)
    if alert:
        session.refresh(alert)
    return {"reading": reading, "prediction": prediction, "alert": alert}


def require(session, prediction_id):
    prediction = predictions.get(session, prediction_id)
    if prediction is None:
        raise NotFoundError("Prediction not found.")
    return prediction


def explain(request, model):
    decision = decide(request.features(), request.objective, model)    # also supplies the warnings
    with _explain_lock:
        explanation = explain_prediction(request.features(), top_n=request.top_n, model=model)
    return {**decision, **{k: explanation[k] for k in ("base_value", "top_features", "other_features_total", "note")}}
