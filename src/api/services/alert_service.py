"""When to raise an alert, how repeats are merged, and which status changes are allowed."""

from datetime import datetime, timezone

from database.models import RISK_LEVELS, MaintenanceAlert
from database.repositories import alerts

from .errors import ConflictError, NotFoundError

TRANSITIONS = {"open": {"acknowledged", "resolved"}, "acknowledged": {"resolved"}, "resolved": set()}


def _rank(level):
    return RISK_LEVELS.index(level)


def evaluate(session, prediction, machine, min_risk_level):
    """
    Alert when the model predicts a failure OR the risk level reaches `min_risk_level`.

    While an alert for the same machine and condition is unresolved, a repeat only updates its count,
    time and (upwards only) severity. The caller holds a lock on the machine row and commits.
    """
    if not (prediction.predicted_failure or _rank(prediction.risk_level) >= _rank(min_risk_level)):
        return None
    alert_type = "predicted_failure" if prediction.predicted_failure else "elevated_risk"

    existing = alerts.get_active(session, machine.id, alert_type)
    if existing:
        existing.occurrence_count += 1
        existing.last_seen_at = datetime.now(timezone.utc)
        if _rank(prediction.risk_level) > _rank(existing.severity):
            existing.severity = prediction.risk_level
        return existing

    condition = "a failure alert" if prediction.predicted_failure else "an elevated risk"
    alert = MaintenanceAlert(
        machine_id=machine.id, prediction_id=prediction.id, alert_type=alert_type, severity=prediction.risk_level,
        message=(f"Model {prediction.model_version} raised {condition} for machine {machine.machine_code} "
                 f"(score {prediction.failure_probability}, risk {prediction.risk_level}). Inspection advised."))
    session.add(alert)
    session.flush()
    return alert


def require(session, alert_id, for_update=False):
    alert = alerts.get(session, alert_id, for_update=for_update)
    if alert is None:
        raise NotFoundError("Alert not found.")
    return alert


def change_status(session, alert_id, status, user_id):
    alert = require(session, alert_id, for_update=True)
    if status != alert.status:          # repeating the current status changes nothing
        if status not in TRANSITIONS[alert.status]:
            raise ConflictError(f"An alert cannot change from '{alert.status}' to '{status}'.")
        alert.status = status
        if status == "acknowledged":
            alert.acknowledged_by = user_id
        else:
            alert.resolved_by = user_id
            alert.resolved_at = datetime.now(timezone.utc)
    session.commit()
    return alert
