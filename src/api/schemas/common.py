"""Schemas shared by several routes: errors, health and model information."""

from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel

Item = TypeVar("Item")


class Page(BaseModel, Generic[Item]):
    items: list[Item]
    total: int
    limit: int
    offset: int


class ErrorDetail(BaseModel):
    field: str | None = None
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] = []


class ErrorResponse(BaseModel):
    error: ErrorBody


class HealthResponse(BaseModel):
    status: Literal["ok", "unavailable"]
    api_version: str
    environment: str
    model_loaded: bool
    database_connected: bool
    model_version: str | None = None


class ModelInfoResponse(BaseModel):
    model_version: str
    algorithm: str
    created_at_utc: str
    default_objective: str
    thresholds: dict[str, float]
    risk_bands: list[dict[str, Any]]
    validation_metrics: dict[str, Any]
    evaluation_status: dict[str, Any]
    input_features: list[dict[str, Any]]
    limitations: list[str]


_ERRORS = {401: ("Authentication required", "not_authenticated", "Valid credentials are required."),
           403: ("Not permitted", "forbidden", "Your role does not allow this action."),
           404: ("Not found", "not_found", "The resource was not found."),
           409: ("Conflict", "conflict", "The request conflicts with the current data."),
           422: ("Invalid input", "validation_error", "The request is not valid."),
           500: ("Unexpected server error", "internal_error", "An unexpected error occurred."),
           503: ("Service unavailable", "database_unavailable", "The database is not available.")}


def error_responses(*codes):
    """OpenAPI entries for the error status codes a route can return."""
    return {c: {"model": ErrorResponse, "description": _ERRORS[c][0], "content": {"application/json": {
        "example": {"error": {"code": _ERRORS[c][1], "message": _ERRORS[c][2], "details": []}}}}} for c in codes}
