"""
Request and response schemas for predictions.

Field names are the snake_case aliases the prediction engine already accepts, and the limits are read from
the engine's FEATURE_DEFINITIONS, so there is one source of truth. The relationship between inputs
(process temperature above air temperature) is checked by the engine itself.
"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

from ml.validation import FEATURE_DEFINITIONS

_SPECS = {f["alias"]: f for f in FEATURE_DEFINITIONS}

Objective = Literal["A", "B", "C"]
RiskLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]

EXAMPLE_INPUT = {"type": "M", "air_temperature_k": 298.1, "process_temperature_k": 308.6,
                 "rotational_speed_rpm": 1551, "torque_nm": 42.8, "tool_wear_min": 0}
# Real output of model 1.0.1 for EXAMPLE_INPUT (ID and time are illustrative).
EXAMPLE_PREDICTION = {"prediction_id": "3f0c1a52-7c1e-4a7e-9a55-0d8f2b6c9e10", "created_at": "2026-12-27T10:00:00Z",
                      "predicted_failure": 0, "failure_probability": 0.0009, "risk_level": "LOW",
                      "model_version": "1.0.1", "objective": "A", "alert_threshold": 0.215, "warnings": []}


def _number(alias):
    """A strict number (no numeric strings or booleans) with the engine's physical limits."""
    spec = _SPECS[alias]
    lower = "ge" if spec.get("min_inclusive", True) else "gt"
    return Field(..., strict=True, allow_inf_nan=False, le=spec["plausible_max"],
                 description=f"{spec['description']} [{spec['unit']}]", **{lower: spec["plausible_min"]})


class SensorValues(BaseModel):
    """The five measurements, shared by ad-hoc predictions and stored readings."""

    model_config = ConfigDict(extra="forbid")

    air_temperature_k: float = _number("air_temperature_k")
    process_temperature_k: float = _number("process_temperature_k")
    rotational_speed_rpm: float = _number("rotational_speed_rpm")
    torque_nm: float = _number("torque_nm")
    tool_wear_min: float = _number("tool_wear_min")



class SensorReading(SensorValues):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [EXAMPLE_INPUT]})

    type: str = Field(..., description=_SPECS["type"]["description"], json_schema_extra={"enum": _SPECS["type"]["allowed_values"]})

    @field_validator("type")
    @classmethod
    def _supported_type(cls, value):
        allowed = _SPECS["type"]["allowed_values"]
        if value.strip().upper() not in allowed:
            raise ValueError(f"unsupported machine type; allowed values are {allowed}")
        return value        # the engine normalises case and reports it as a warning

    def features(self):
        """Only the six model inputs, in the form the engine accepts."""
        return self.model_dump(include=set(_SPECS))


class PredictionRequest(SensorReading):
    objective: Objective | None = Field(None, description="Alert threshold to apply. Omit to use the model's default (A).")


class ExplanationRequest(PredictionRequest):
    top_n: int = Field(5, ge=1, le=12, strict=True, description="Number of most influential features to return.")


class PredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, json_schema_extra={"examples": [EXAMPLE_PREDICTION]})

    prediction_id: UUID = Field(validation_alias=AliasChoices("id", "prediction_id"))
    machine_id: int | None = None
    sensor_reading_id: int | None = None
    created_at: datetime
    predicted_failure: Literal[0, 1] = Field(..., description="1 = failure alert (score >= alert_threshold)")
    failure_probability: float = Field(..., ge=0, le=1, description="Model score. NOT a calibrated real-world probability.")
    risk_level: RiskLevel
    model_version: str
    objective: Objective
    alert_threshold: float
    warnings: list[str]


class FeatureContribution(BaseModel):
    feature: str
    value: float
    contribution: float = Field(..., description="Points of model score added (+) or removed (-)")
    direction: str
    engineered_from: str | None = None


class ExplanationResponse(BaseModel):
    predicted_failure: Literal[0, 1]
    failure_probability: float
    risk_level: RiskLevel
    model_version: str
    objective: Objective
    alert_threshold: float
    warnings: list[str]
    base_value: float
    top_features: list[FeatureContribution]
    other_features_total: float
    note: str
