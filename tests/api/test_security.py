import base64

import pytest

from api.core.rate_limit import FailedLoginLimiter


def header(email, password):
    return {"Authorization": "Basic " + base64.b64encode(f"{email}:{password}".encode()).decode()}


def test_limiter_blocks_then_releases():
    now = [0.0]
    limiter = FailedLoginLimiter(max_failures=3, window_seconds=60, clock=lambda: now[0])
    for _ in range(3):
        assert limiter.retry_after("a") == 0
        limiter.record_failure("a")
    assert limiter.retry_after("a") == 61 and limiter.retry_after("b") == 0
    now[0] = 61
    assert limiter.retry_after("a") == 0


def test_repeated_wrong_passwords_get_429(make_client):
    client = make_client(role=None)
    codes = [client.get("/api/v1/machines", headers=header("admin@example.test", "wrong")).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
    blocked = client.get("/api/v1/machines", headers=header("admin@example.test", "test-only-password-123"))
    assert blocked.status_code == 429 and blocked.json()["error"]["code"] == "too_many_attempts"
    assert int(blocked.headers["Retry-After"]) > 0
    assert client.get("/api/v1/machines", headers=header("viewer@example.test", "test-only-password-123")).status_code == 200


@pytest.mark.parametrize("path", ["/api/v1/machines", "/api/v1/alerts", "/api/v1/predictions", "/api/v1/model/info",
                                  "/api/v1/readings/1", "/api/v1/machines/1/readings"])
def test_every_data_route_needs_a_login(make_client, path):
    assert make_client(role=None).get(path).status_code == 401
