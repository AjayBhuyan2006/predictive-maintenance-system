"""Database, machine, reading, history, alert and permission tests on a real PostgreSQL test database."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from alembic import command
from conftest import PASSWORD, auth
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from database.models import MaintenanceAlert, Prediction, SensorReading, User
from database.repositories import users
from database.security import verify_password

M = "/api/v1/machines"
HEALTHY = {"air_temperature_k": 298.1, "process_temperature_k": 308.6, "rotational_speed_rpm": 1551,
           "torque_nm": 42.8, "tool_wear_min": 0}
FAILURE = {"air_temperature_k": 304.0, "process_temperature_k": 313.2, "rotational_speed_rpm": 1271,
           "torque_nm": 68.6, "tool_wear_min": 161}
NEW = {"machine_code": "TEST-002", "machine_name": "Second test machine", "machine_type": "M"}


def count(db, model):
    with db() as session:
        return session.scalar(select(func.count()).select_from(model))


def submit(client, machine, values=HEALTHY, **extra):
    r = client.post(f"{M}/{machine['id']}/readings", json={**values, **extra})
    assert r.status_code == 201, r.text
    return r.json()


# ----- database -----

def test_connectivity_and_migrations_match_models(client, db, alembic_config):
    with db() as session:
        assert session.scalar(text("SELECT 1")) == 1
    command.check(alembic_config)           # raises if the models and migrations differ
    assert client.get("/api/v1/health").json()["database_connected"] is True


@pytest.mark.parametrize("row", [
    SensorReading(machine_id=999, machine_type="M", recorded_at=datetime.now(timezone.utc), **HEALTHY),
    Prediction(machine_id=999, sensor_reading_id=999, predicted_failure=0, failure_probability=0.1,
               risk_level="LOW", model_version="t", objective="A", alert_threshold=0.2, warnings=[]),
    MaintenanceAlert(machine_id=999, prediction_id=uuid.uuid4(), alert_type="predicted_failure",
                     severity="HIGH", message="test"),
])
def test_invalid_foreign_keys_are_rejected(db, row):
    with db() as session, pytest.raises(IntegrityError):
        session.add(row)
        session.commit()


@pytest.mark.parametrize("url", ["", "postgresql://nobody:wrong@127.0.0.1:1/none_test"])
def test_database_unavailable(make_client, url):
    c = make_client(database_url=url)
    health = c.get("/api/v1/health")
    assert health.status_code == 503 and health.json()["database_connected"] is False
    r = c.get(M)
    assert r.status_code == 503 and r.json()["error"]["code"] == "database_unavailable"
    assert "wrong" not in r.text


# ----- security -----

def test_login_is_required(make_client):
    c = make_client(role=None)
    for path in (M, "/api/v1/alerts", "/api/v1/predictions", "/api/v1/model/info"):
        r = c.get(path)
        assert r.status_code == 401 and r.headers["WWW-Authenticate"] == "Basic"
    wrong = {"Authorization": "Basic YWRtaW5AZXhhbXBsZS50ZXN0Ondyb25n"}
    assert c.get(M, headers=wrong).status_code == 401


def test_roles(make_client, machine):
    viewer, operator = make_client("viewer"), make_client("operator")
    assert viewer.get(M).status_code == 200
    assert viewer.post(f"{M}/{machine['id']}/readings", json=HEALTHY).status_code == 403
    assert viewer.patch("/api/v1/alerts/1/status", json={"status": "resolved"}).status_code == 403
    assert operator.post(M, json=NEW).status_code == 403
    assert operator.delete(f"{M}/{machine['id']}").status_code == 403
    assert operator.post(f"{M}/{machine['id']}/readings", json=HEALTHY).status_code == 201


def test_passwords_are_hashed(db):
    with db() as session:
        users.add(session, "New", " New@Example.TEST ", PASSWORD, "viewer")
        session.commit()
        stored = session.scalar(select(User).where(User.email == "new@example.test")).password_hash
    assert PASSWORD not in stored and verify_password(PASSWORD, stored) and not verify_password("x", stored)


def test_sql_text_is_stored_as_data(client):
    name = "x'); DROP TABLE users;--"
    assert client.post(M, json={**NEW, "machine_name": name}).json()["machine_name"] == name
    assert client.get(M).status_code == 200


# ----- machines -----

def test_machine_crud_and_soft_delete(client, db, machine):
    url = f"{M}/{machine['id']}"
    assert client.get(url).json()["status"] == "active"
    updated = client.put(url, json={**NEW, "location": "Bay 1", "status": "maintenance"})
    assert updated.status_code == 200 and updated.json()["location"] == "Bay 1"
    assert client.get(M).json()["total"] == 1

    submit(client, machine, FAILURE)
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404 and client.delete(url).status_code == 404
    assert client.get(M).json()["total"] == 0
    assert client.get(M, params={"include_deleted": True}).json()["items"][0]["status"] == "retired"
    assert client.post(f"{url}/readings", json=HEALTHY).status_code == 404
    assert client.get(f"{url}/predictions").json()["total"] == 1          # history is kept
    assert count(db, SensorReading) == 1 and count(db, MaintenanceAlert) == 1


def test_duplicate_code_and_invalid_machine(client, machine):
    r = client.post(M, json={**NEW, "machine_code": "TEST-001"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict"
    for bad in ({"machine_type": "X"}, {"machine_code": "a b"}, {"machine_name": "  "}, {"status": "retired"},
                {"location": "a\u0000b"}, {"id": 5}):
        assert client.post(M, json={**NEW, **bad}).status_code == 422, bad


def test_missing_machine(client):
    for r in (client.get(f"{M}/999"), client.put(f"{M}/999", json=NEW), client.delete(f"{M}/999"),
              client.post(f"{M}/999/readings", json=HEALTHY), client.get(f"{M}/999/readings"),
              client.get(f"{M}/999/predictions"), client.get("/api/v1/readings/999"), client.get("/api/v1/alerts/999")):
        assert r.status_code == 404, r.request.url
    assert client.get(f"{M}/99999999999").status_code == 422


# ----- readings and predictions -----

def test_reading_and_prediction_are_stored(client, db, machine):
    body = submit(client, machine)
    reading, prediction = body["reading"], body["prediction"]
    assert body["alert"] is None
    assert reading["machine_id"] == machine["id"] and reading["machine_type"] == "H"
    assert prediction["sensor_reading_id"] == reading["id"] and prediction["machine_id"] == machine["id"]
    assert client.get(f"/api/v1/readings/{reading['id']}").json() == {"reading": reading, "prediction": prediction}
    assert client.get(f"/api/v1/predictions/{prediction['prediction_id']}").json() == prediction
    assert (count(db, SensorReading), count(db, Prediction)) == (1, 1)


@pytest.mark.parametrize("change", [{"torque_nm": 0}, {"process_temperature_k": 290}, {"type": "M"},
                                    {"recorded_at": "2026-01-01T00:00:00"}, {"recorded_at": "2999-01-01T00:00:00Z"}])
def test_invalid_reading_stores_nothing(client, db, machine, change):
    assert client.post(f"{M}/{machine['id']}/readings", json={**HEALTHY, **change}).status_code == 422
    assert count(db, SensorReading) == 0


@pytest.mark.parametrize("target", ["prediction_service.predict_failure", "alert_service.evaluate"])
def test_failure_rolls_back_the_whole_reading(client, db, machine, monkeypatch, target):
    def fail(*args, **kwargs):
        raise RuntimeError("boom")
    monkeypatch.setattr(f"api.services.{target}", fail)
    assert client.post(f"{M}/{machine['id']}/readings", json=FAILURE).status_code == 500
    assert (count(db, SensorReading), count(db, Prediction), count(db, MaintenanceAlert)) == (0, 0, 0)


# ----- alerts -----

def test_alert_creation_deduplication_and_status(client, db, machine):
    first = submit(client, machine, FAILURE)["alert"]
    assert (first["alert_type"], first["severity"], first["status"]) == ("predicted_failure", "CRITICAL", "open")
    again = submit(client, machine, FAILURE)["alert"]
    assert again["id"] == first["id"] and again["occurrence_count"] == 2
    assert count(db, MaintenanceAlert) == 1 and count(db, Prediction) == 2

    url = f"/api/v1/alerts/{first['id']}/status"
    acknowledged = client.patch(url, json={"status": "acknowledged"}).json()
    assert acknowledged["status"] == "acknowledged" and acknowledged["acknowledged_by"] == 3
    assert submit(client, machine, FAILURE)["alert"]["id"] == first["id"]     # still unresolved
    resolved = client.patch(url, json={"status": "resolved"}).json()
    assert resolved["resolved_at"] and resolved["resolved_by"] == 3
    assert client.patch(url, json={"status": "acknowledged"}).status_code == 409
    assert client.patch(url, json={"status": "open"}).status_code == 422

    new = submit(client, machine, FAILURE)["alert"]
    assert new["id"] != first["id"]
    for status, total in (("open", 1), ("resolved", 1), ("acknowledged", 0)):
        assert client.get("/api/v1/alerts", params={"status": status}).json()["total"] == total
    assert client.get(f"/api/v1/alerts/{new['id']}").json() == new


def test_alert_risk_level_setting(make_client, machine):
    alert = submit(make_client(alert_min_risk_level="LOW"), machine)["alert"]
    assert (alert["alert_type"], alert["severity"]) == ("elevated_risk", "LOW")


def test_concurrent_readings_open_one_alert(client, db, machine):
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lambda _: submit(client, machine, FAILURE), range(12)))
    assert len({r["alert"]["id"] for r in results}) == 1
    with db() as session:
        assert session.scalar(select(MaintenanceAlert.occurrence_count)) == 12


# ----- history: pagination and filters -----

def test_pagination_and_filters(client, machine):
    other = client.post(M, json=NEW).json()
    for _ in range(3):
        submit(client, machine)
    submit(client, other, FAILURE)
    url = "/api/v1/predictions"

    pages = [client.get(url, params={"limit": 3, "offset": o}).json() for o in (0, 3)]
    assert [p["total"] for p in pages] == [4, 4] and [len(p["items"]) for p in pages] == [3, 1]
    assert len({i["prediction_id"] for p in pages for i in p["items"]}) == 4
    assert client.get(url, params={"machine_id": machine["id"]}).json()["total"] == 3
    assert client.get(f"{M}/{other['id']}/predictions").json()["total"] == 1
    assert client.get(url, params={"risk_level": "CRITICAL"}).json()["total"] == 1
    assert client.get(url, params={"risk_level": "LOW", "machine_id": other["id"]}).json()["total"] == 0

    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    assert client.get(url, params={"from": past, "to": future}).json()["total"] == 4
    assert client.get(url, params={"from": future}).json()["total"] == 0
    assert client.get(url, params={"to": past}).json()["total"] == 0
    for bad in ({"from": future, "to": past}, {"from": "2026-01-01T00:00:00"}, {"limit": 101}, {"risk_level": "BAD"}):
        assert client.get(url, params=bad).status_code == 422, bad


def test_reading_history_filters_on_recorded_time(client, machine):
    submit(client, machine, recorded_at="2026-01-10T00:00:00Z")
    submit(client, machine)
    url = f"{M}/{machine['id']}/readings"
    assert client.get(url).json()["total"] == 2
    old = client.get(url, params={"to": "2026-02-01T00:00:00Z"}).json()
    assert old["total"] == 1 and old["items"][0]["recorded_at"].startswith("2026-01-10")
