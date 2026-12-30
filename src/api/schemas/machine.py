from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints


def _no_nul(value):
    if "\x00" in value:             # PostgreSQL text cannot hold it
        raise ValueError("must not contain NUL characters")
    return value


def _text(max_length, pattern=None):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length, pattern=pattern),
                     AfterValidator(_no_nul)]


MachineType = Literal["L", "M", "H"]
MachineStatus = Literal["active", "maintenance", "inactive", "retired"]


class MachineInput(BaseModel):
    """Body of POST and PUT (PUT replaces every field). `retired` is set only by DELETE."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [
        {"machine_code": "DEMO-001", "machine_name": "Example machine (not real)", "machine_type": "M",
         "location": "Test bench", "status": "active", "installation_date": "2026-01-15"}]})

    machine_code: _text(50, r"^[A-Za-z0-9._-]+$")
    machine_name: _text(100)
    machine_type: MachineType
    location: _text(100) | None = None
    status: Literal["active", "maintenance", "inactive"] = "active"
    installation_date: date | None = None


class MachineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_code: str
    machine_name: str
    machine_type: MachineType
    location: str | None
    status: MachineStatus
    installation_date: date | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
