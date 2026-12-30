"""
Fixtures for the API and database tests.

They need a PostgreSQL database used ONLY for tests, given in PM_TEST_DATABASE_URL (environment or .env).
Its name must end in `_test`, because every run drops and rebuilds its tables. All records are synthetic.
"""

import base64
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url

from api.core.config import Settings
from api.main import create_app
from database.repositories import users
from database.security import hash_password
from database.models import User
from database.session import build_engine, build_session_factory, normalise_url

ROOT = Path(__file__).resolve().parents[2]
PASSWORD = "test-only-password-123"
PASSWORD_HASH = hash_password(PASSWORD)     # hashed once to keep the tests fast


def auth(role):
    token = base64.b64encode(f"{role}@example.test:{PASSWORD}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


@pytest.fixture(scope="session")
def database_url():
    url = os.environ.get("PM_TEST_DATABASE_URL") or dotenv_values(ROOT / ".env").get("PM_TEST_DATABASE_URL")
    if not url:
        pytest.skip("PM_TEST_DATABASE_URL is not set; database and API tests were skipped")
    if not (make_url(normalise_url(url)).database or "").endswith("_test"):
        pytest.exit("PM_TEST_DATABASE_URL must name a database ending in '_test' (its data is destroyed).", returncode=2)
    return url


@pytest.fixture(scope="session")
def alembic_config(database_url):
    config = Config(str(ROOT / "alembic.ini"))
    config.attributes["url"] = database_url
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    return config


@pytest.fixture(scope="session")
def engine(database_url, alembic_config):
    engine = build_engine(database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    """An emptied database holding one user per role. Returns a session factory."""
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE maintenance_alerts, predictions, sensor_readings, machines, users "
                                "RESTART IDENTITY CASCADE"))
    factory = build_session_factory(engine)
    with factory() as session:
        for role in ("viewer", "operator", "admin"):
            session.add(User(name=f"Test {role}", email=f"{role}@example.test", password_hash=PASSWORD_HASH, role=role))
        session.commit()
    return factory


@pytest.fixture
def make_client(db, database_url):
    opened = []

    def make(role="admin", **settings):
        settings.setdefault("environment", "testing")
        settings.setdefault("database_url", database_url)
        client = TestClient(create_app(Settings(**settings)), headers=auth(role) if role else {})
        client.__enter__()
        opened.append(client)
        return client

    yield make
    for client in opened:
        client.__exit__(None, None, None)


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def machine(client):
    r = client.post("/api/v1/machines", json={"machine_code": "TEST-001", "machine_name": "Test machine", "machine_type": "H"})
    assert r.status_code == 201, r.text
    return r.json()
