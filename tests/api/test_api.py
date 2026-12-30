"""API tests for the model endpoints (Phase 7, now with login and database storage)."""

import uuid

import pytest
from fastapi.testclient import TestClient

from conftest import auth

from api import dependencies
from api.core.config import Settings
from api.main import create_app
from api.services import prediction_service
from ml import ModelCompatibilityError, ModelIntegrityError

HEALTHY = {"type": "M", "air_temperature_k": 298.1, "process_temperature_k": 308.6,
           "rotational_speed_rpm": 1551, "torque_nm": 42.8, "tool_wear_min": 0}
FAILURE = {"type": "H", "air_temperature_k": 304.0, "process_temperature_k": 313.2,
           "rotational_speed_rpm": 1271, "torque_nm": 68.6, "tool_wear_min": 161}
URL = "/api/v1/predictions"
SECRET = "/srv/secret/model.joblib"


def _raise(error):
    def fail(*args, **kwargs):
        raise error
    return fail


def test_health(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok" and r.json()["model_loaded"] is True
    assert r.headers["X-Request-ID"]


def test_model_info(client):
    body = client.get("/api/v1/model/info").json()
    assert body["thresholds"] == {"A": 0.215, "B": 0.535, "C": 0.395}
    assert body["evaluation_status"]["held_out_test_set_evaluated_for_this_model"] is True
    assert len(body["input_features"]) == 6


@pytest.mark.parametrize("reading, failed, score, level", [(HEALTHY, 0, 0.0009, "LOW"), (FAILURE, 1, 0.8086, "CRITICAL")])
def test_valid_prediction_and_retrieval(client, reading, failed, score, level):
    r = client.post(URL, json=reading)
    assert r.status_code == 201
    body = r.json()
    assert (body["predicted_failure"], body["failure_probability"], body["risk_level"]) == (failed, score, level)
    assert client.get(r.headers["Location"]).json() == body


def test_selected_objective_and_warnings(client):
    body = client.post(URL, json={**HEALTHY, "type": "m", "torque_nm": 90, "objective": "B"}).json()
    assert body["objective"] == "B" and body["alert_threshold"] == 0.535
    assert len(body["warnings"]) >= 2


@pytest.mark.parametrize("change", [
    {"type": "X"}, {"type": 1}, {"torque_nm": "42.8"}, {"torque_nm": True}, {"torque_nm": 0},
    {"torque_nm": 1001}, {"tool_wear_min": -1}, {"air_temperature_k": None}, {"objective": "D"},
    {"machine_id": 7}, {"process_temperature_k": 298.0},
])
def test_invalid_input(client, change):
    r = client.post(URL, json={**HEALTHY, **change})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error" and r.json()["error"]["details"]


@pytest.mark.parametrize("field", list(HEALTHY))
def test_missing_field(client, field):
    r = client.post(URL, json={k: v for k, v in HEALTHY.items() if k != field})
    assert r.status_code == 422
    assert field in [d["field"] for d in r.json()["error"]["details"]]


@pytest.mark.parametrize("content", ["{not json", "[]", '{"type": "M", "torque_nm": NaN}'])
def test_malformed_body(client, content):
    r = client.post(URL, content=content, headers={"Content-Type": "application/json"})
    assert r.status_code == 422


@pytest.mark.parametrize("error", [FileNotFoundError(SECRET), ModelIntegrityError(SECRET),
                                   ModelCompatibilityError(SECRET), KeyError(SECRET)])
def test_model_loading_errors(make_client, monkeypatch, error):
    monkeypatch.setattr(dependencies, "load_model", _raise(error))
    c = make_client()                                    # startup must survive the failure
    health = c.get("/api/v1/health")
    assert health.status_code == 503 and health.json()["model_loaded"] is False
    for r in (c.get("/api/v1/model/info"), c.post(URL, json=HEALTHY), c.post(f"{URL}/explain", json=HEALTHY)):
        assert r.status_code == 503 and r.json()["error"]["code"] == "model_unavailable"
        assert SECRET not in r.text


def test_missing_model_folder(make_client, tmp_path):
    r = make_client(model_dir=tmp_path).post(URL, json=HEALTHY)
    assert r.status_code == 503 and str(tmp_path) not in r.text


def test_prediction_error_is_hidden(client, monkeypatch):
    monkeypatch.setattr(prediction_service, "predict_failure", _raise(RuntimeError(SECRET)))
    r = client.post(URL, json=HEALTHY)
    assert r.status_code == 500 and r.json()["error"]["code"] == "internal_error"
    assert SECRET not in r.text and "Traceback" not in r.text


def test_explanation(client):
    r = client.post(f"{URL}/explain", json={**FAILURE, "top_n": 12})
    assert r.status_code == 200
    body = r.json()
    total = body["base_value"] + sum(f["contribution"] for f in body["top_features"]) + body["other_features_total"]
    assert total == pytest.approx(body["failure_probability"], abs=0.002)
    assert len(body["top_features"]) == 12 and body["predicted_failure"] == 1


def test_explanation_without_shap(client, monkeypatch):
    monkeypatch.setattr(prediction_service, "explain_prediction", _raise(ImportError(SECRET)))
    r = client.post(f"{URL}/explain", json=HEALTHY)
    assert r.status_code == 503 and SECRET not in r.text


def test_unknown_and_invalid_prediction_id(client):
    assert client.get(f"{URL}/{uuid.uuid4()}").status_code == 404
    assert client.get(f"{URL}/abc").status_code == 422


def test_prediction_survives_restart(make_client):
    location = make_client().post(URL, json=HEALTHY).headers["Location"]
    assert make_client().get(location).status_code == 200


def test_swagger_and_openapi(client):
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    m = "/api/v1/machines"
    assert set(paths) == {"/api/v1/health", "/api/v1/model/info", URL, f"{URL}/explain", f"{URL}/{{prediction_id}}",
                          m, f"{m}/{{machine_id}}", f"{m}/{{machine_id}}/readings", f"{m}/{{machine_id}}/predictions",
                          "/api/v1/readings/{reading_id}", "/api/v1/alerts", "/api/v1/alerts/{alert_id}",
                          "/api/v1/alerts/{alert_id}/status", "/api/v1/auth/register"}


def test_cors_only_for_configured_origins(make_client):
    c = make_client(cors_origins=("http://localhost:5173",))
    allowed = c.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    other = c.get("/api/v1/health", headers={"Origin": "http://evil.example"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in other.headers


def test_settings_from_env():
    s = Settings.from_env({"PM_ENV": "Production", "PM_LOG_LEVEL": "debug", "PM_MODEL_DIR": "artifacts/production"})
    assert (s.environment, s.log_level) == ("production", "DEBUG") and s.model_dir.is_absolute()
    with pytest.raises(ValueError):
        Settings.from_env({"PM_ENV": "prod"})
    with pytest.raises(ValueError):
        Settings.from_env({"PM_ALERT_MIN_RISK_LEVEL": "severe"})
    assert "s3cret" not in repr(Settings.from_env({"PM_DATABASE_URL": "postgresql://u:s3cret@h/d"}))
