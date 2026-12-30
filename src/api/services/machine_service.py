from datetime import datetime, timezone

from database.models import Machine
from database.repositories import machines

from .errors import ConflictError, NotFoundError


def require(session, machine_id, include_deleted=False, for_update=False):
    machine = machines.get(session, machine_id, include_deleted=include_deleted, for_update=for_update)
    if machine is None:
        raise NotFoundError("Machine not found.")
    return machine


def create(session, data):
    machine = Machine(**data.model_dump())
    session.add(machine)
    session.commit()            # a duplicate machine_code raises IntegrityError -> 409
    return machine


def update(session, machine_id, data):
    machine = require(session, machine_id, for_update=True)
    for field, value in data.model_dump().items():
        setattr(machine, field, value)
    session.commit()
    session.refresh(machine)
    return machine


def soft_delete(session, machine_id):
    """Retire the machine. Its readings, predictions and alerts are kept."""
    machine = require(session, machine_id, for_update=True)
    machine.status = "retired"
    machine.deleted_at = datetime.now(timezone.utc)
    session.commit()


def ensure_accepts_readings(machine):
    if machine.status == "retired":
        raise ConflictError("The machine is retired and cannot receive readings.")
