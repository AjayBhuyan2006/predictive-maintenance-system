from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

AlertStatus = Literal["open", "acknowledged", "resolved"]


class AlertStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["acknowledged", "resolved"]


class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_id: int
    prediction_id: UUID
    alert_type: str
    severity: str
    message: str
    status: AlertStatus
    occurrence_count: int
    created_at: datetime
    last_seen_at: datetime
    acknowledged_by: int | None
    resolved_by: int | None
    resolved_at: datetime | None
