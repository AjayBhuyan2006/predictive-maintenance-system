from datetime import datetime, timedelta, timezone

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from .alert import AlertResponse
from .prediction import Objective, PredictionResponse, SensorValues


class ReadingInput(SensorValues):
    """The machine type comes from the machine record."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [
        {"air_temperature_k": 298.1, "process_temperature_k": 308.6, "rotational_speed_rpm": 1551,
         "torque_nm": 42.8, "tool_wear_min": 0}]})

    recorded_at: AwareDatetime | None = Field(None, description="When measured, with time zone. Default: now.")
    objective: Objective | None = None

    @field_validator("recorded_at")
    @classmethod
    def _not_in_future(cls, value):
        if value and value > datetime.now(timezone.utc) + timedelta(minutes=5):
            raise ValueError("must not be in the future")
        return value


class ReadingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_id: int
    machine_type: str
    air_temperature_k: float
    process_temperature_k: float
    rotational_speed_rpm: float
    torque_nm: float
    tool_wear_min: float
    recorded_at: datetime
    created_at: datetime


class ReadingDetail(BaseModel):
    reading: ReadingResponse
    prediction: PredictionResponse | None


class ReadingResult(ReadingDetail):
    alert: AlertResponse | None = Field(description="The alert opened or updated by this reading, if any.")
