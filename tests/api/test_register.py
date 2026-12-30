import base64

from sqlalchemy import select

from api.core.config import Settings
from database.models import User

URL = "/api/v1/auth/register"
NEW = {"name": "New Person", "email": "New@Example.test", "password": "a-long-test-password"}


def header(email, password):
    return {"Authorization": "Basic " + base64.b64encode(f"{email}:{password}".encode()).decode()}


def test_off_by_default(make_client, db):
    assert Settings.from_env({}).allow_registration is False
    assert make_client(role=None).post(URL, json=NEW).status_code == 403
    with db() as s:
        assert s.scalar(select(User).where(User.email == "new@example.test")) is None


def test_creates_a_viewer_who_can_only_read(make_client, db):
    client = make_client(role=None, allow_registration=True)
    r = client.post(URL, json=NEW)
    assert r.status_code == 201
    assert r.json() == {"name": "New Person", "email": "new@example.test", "role": "viewer"}
    login = header("new@example.test", NEW["password"])
    assert client.get("/api/v1/machines", headers=login).status_code == 200
    machine = {"machine_code": "X-1", "machine_name": "x", "machine_type": "M"}
    assert client.post("/api/v1/machines", json=machine, headers=login).status_code == 403
    assert client.post(URL, json=NEW).status_code == 409


def test_cannot_choose_a_role_or_use_weak_input(make_client):
    client = make_client(role=None, allow_registration=True)
    for change in ({"role": "admin"}, {"password": "short"}, {"email": "nope"}, {"email": "a:b@c"}, {"name": " "}):
        r = client.post(URL, json={**NEW, **change})
        assert r.status_code == 422, change
        assert NEW["password"] not in r.text


def test_sign_ups_are_rate_limited(make_client):
    client = make_client(role=None, allow_registration=True)
    codes = [client.post(URL, json=NEW).status_code for _ in range(11)]
    assert codes == [201] + [409] * 9 + [429]
