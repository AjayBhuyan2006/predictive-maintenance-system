"""
End-to-end check: real browser -> React -> FastAPI -> model -> PostgreSQL.

    pip install playwright && playwright install chromium
    python scripts/e2e_check.py          (from the project root, after `npm install` in frontend/)

It WIPES the database in PM_TEST_DATABASE_URL (name must end in _test) and creates synthetic records there.
It starts its own servers on ports 8010, 5183 and 5184 and stops them afterwards.
"""

import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dotenv import dotenv_values                                   # noqa: E402
from playwright.sync_api import expect, sync_playwright            # noqa: E402
from sqlalchemy import func, select, text                          # noqa: E402
from sqlalchemy.engine import make_url                             # noqa: E402

from database.models import MaintenanceAlert, Machine, Prediction, SensorReading, User   # noqa: E402
from database.repositories import users                            # noqa: E402
from database.security import hash_password                        # noqa: E402
from database.session import build_engine, build_session_factory, normalise_url          # noqa: E402

API, APP, CROSS = "http://127.0.0.1:8010", "http://localhost:5183", "http://localhost:5184"
PASSWORD = secrets.token_urlsafe(18)
passed = []


def ok(flow, what):
    passed.append(flow)
    print(f"PASS  {flow}  {what}", flush=True)


def wait_for(url):
    for _ in range(90):
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except Exception:
            time.sleep(1)
    sys.exit(f"{url} did not start; see the log files")


def main():
    url = os.environ.get("PM_TEST_DATABASE_URL") or dotenv_values(ROOT / ".env").get("PM_TEST_DATABASE_URL")
    if not url or not (make_url(normalise_url(url)).database or "").endswith("_test"):
        sys.exit("Set PM_TEST_DATABASE_URL to a disposable database whose name ends in _test.")
    env = {**os.environ, "PM_DATABASE_URL": url, "PM_CORS_ORIGINS": f"{APP},{CROSS}", "PM_ALERT_MIN_RISK_LEVEL": "HIGH",
           "PM_ENV": "testing", "PM_MODEL_DIR": "artifacts/production"}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env, check=True, capture_output=True)
    db = build_session_factory(build_engine(url))
    with db() as s:
        s.execute(text("TRUNCATE maintenance_alerts, predictions, sensor_readings, machines, users RESTART IDENTITY CASCADE"))
        for role in ("admin", "viewer"):
            users.add(s, role, f"{role}@example.test", PASSWORD, role)
        s.commit()

    logs = Path(tempfile.mkdtemp())
    print("Logs:", logs)
    node = shutil.which("node") or sys.exit("Node.js not found")
    # --bypass-lock: allow these alongside each other and your own `npm run dev`.
    vite = [node, "node_modules/vite/bin/vite.js", "--bypass-lock"]
    servers = []

    def start(name, command, cwd, extra):
        log = open(logs / f"{name}.log", "w")
        servers.append(subprocess.Popen(command, cwd=cwd, env={**env, **extra}, stdout=log, stderr=log))

    try:
        start("api", [sys.executable, "-m", "uvicorn", "api.main:app", "--app-dir", "src", "--port", "8010"], ROOT, {})
        start("web", vite, ROOT / "frontend", {"FRONTEND_URL": APP, "API_PROXY_TARGET": API, "VITE_API_BASE_URL": "/api/v1"})
        start("web-cors", vite, ROOT / "frontend", {"FRONTEND_URL": CROSS, "VITE_API_BASE_URL": f"{API}/api/v1"})
        for address in (f"{API}/api/v1/health", APP, CROSS):
            wait_for(address)
        flows(db)
    finally:
        for process in servers:
            process.terminate()
    print(f"\n{len(passed)} checks passed.")


def flows(db):
    def one(query):
        with db() as s:
            return s.scalar(query)

    def count(model):
        return one(select(func.count()).select_from(model))

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1366, "height": 850})
        errors, requests = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: "/api/v1/" in r.url and requests.append((r.method, r.url.split("/api/v1")[1])))
        button = lambda name: page.get_by_role("button", name=name, exact=True)
        dialog = lambda: page.get_by_role("dialog")
        nav = lambda name: page.get_by_role("navigation").get_by_role("link", name=name, exact=True).click()

        def see(value):
            expect(page.get_by_text(value).first).to_be_visible()

        def login(role="admin", app=APP, remember=True):
            page.goto(app + "/login")
            page.get_by_label("Email").fill(f"{role}@example.test")
            page.get_by_label("Password").fill(PASSWORD)
            if remember:
                page.get_by_label(re.compile("Stay signed in")).check()
            button("Log in").click()
            expect(button("Sign out")).to_be_visible()

        # A. login / logout
        page.goto(APP + "/alerts")
        expect(page).to_have_url(APP + "/login")
        page.get_by_label("Email").fill("admin@example.test")
        page.get_by_label("Password").fill("wrong-password-000")
        button("Log in").click()
        see("Wrong email or password.")
        login()
        button("Sign out").click()
        expect(page).to_have_url(APP + "/login")
        assert page.evaluate("sessionStorage.getItem('pm.auth')") is None
        page.goto(APP + "/machines")
        expect(page).to_have_url(APP + "/login")
        login(remember=False)
        assert page.evaluate("sessionStorage.length + localStorage.length") == 0
        ok("A", "protected routes, wrong password, login, logout, nothing stored unless asked")

        login()
        nav("Dashboard")
        see("No predictions found.")
        ok("I", "dashboard handles an empty database")

        # B. machines: register, view, update
        nav("Machines")
        button("Register machine").click()
        dialog().get_by_label("Machine code").fill("E2E-001")
        dialog().get_by_label("Machine name").fill("End to end test machine")
        dialog().get_by_label("Machine type").select_option("H")
        dialog().get_by_role("button", name="Register").click()
        page.get_by_role("link", name="View details").click()
        button("Edit").click()
        dialog().get_by_label("Location (optional)").fill("Test bench")
        button("Save changes").click()
        see("Test bench")
        assert one(select(Machine.location)) == "Test bench"
        ok("B", "register, list, view and update a machine; row verified in PostgreSQL")

        # C, D. reading and prediction
        def submit(values):
            nav("New prediction")
            page.get_by_label("Machine").select_option("1")
            for label, value in zip(["Air temperature", "Process temperature", "Rotational speed", "Torque", "Tool wear"], values):
                page.get_by_label(re.compile("^" + label)).fill(str(value))
            with page.expect_response(lambda r: r.url.endswith("/machines/1/readings") and r.request.method == "POST") as got:
                button("Save reading and predict").click()
            return got.value.json()

        body = submit([304, 313.2, 1271, 68.6, 161])
        p_ = body["prediction"]
        result = page.locator("section", has_text="Prediction result")
        for shown in (f"{p_['failure_probability']:.4f}", "1: failure alert", p_["model_version"]):
            expect(result).to_contain_text(shown)
        expect(result).to_contain_text(p_["risk_level"], ignore_case=True)
        explanation = page.locator("section", has_text="Important contributing features")
        expect(explanation.get_by_role("row")).to_have_count(6)
        ok("C", "reading submitted from the form")
        ok("D", f"screen matches the API response ({p_['failure_probability']}, {p_['risk_level']}) with 5 contributing features")

        # E. storage
        with db() as s:
            stored = s.scalars(select(Prediction)).one()
            reading = s.scalars(select(SensorReading)).one()
        assert (str(stored.id), stored.failure_probability, stored.risk_level, stored.model_version) == (
            p_["prediction_id"], p_["failure_probability"], p_["risk_level"], p_["model_version"])
        assert (reading.torque_nm, stored.sensor_reading_id) == (68.6, reading.id)
        ok("E", "reading and prediction in PostgreSQL equal the response")

        submit([298.1, 308.6, 1551, 42.8, 0])
        see("0: no alert")

        # F. history
        nav("Prediction history")
        see("1–2 of 2")
        page.get_by_label("Risk level").select_option("CRITICAL")
        see("1–1 of 1")
        page.get_by_label("Risk level").select_option("")
        page.get_by_label("Search").fill("e2e-001")
        see("1–2 of 2")
        nav("Machines")
        page.get_by_role("link", name="View details").click()
        see("Sensor trends (newest 100 readings)")
        see("1–2 of 2")
        ok("F", "history filters, search, reading history and per-machine predictions")

        # G, H. alerts
        nav("Alerts")
        see("raised a failure alert")
        page.get_by_label("Machine", exact=True).select_option("1")
        see("1–1 of 1")
        ok("G", "generated alert listed and filtered")
        button("Acknowledge").click()
        dialog().get_by_role("button", name="Acknowledge").click()
        see("No alerts match.")
        assert one(select(MaintenanceAlert.status)) == "acknowledged"
        page.get_by_label("Alert status").select_option("acknowledged")
        button("Resolve").click()
        dialog().get_by_role("button", name="Resolve").click()
        see("No alerts match.")
        assert one(select(MaintenanceAlert.status)) == "resolved" and one(select(MaintenanceAlert.resolved_at))
        ok("H", "acknowledge and resolve, status verified in PostgreSQL")

        # I. dashboard
        requests.clear()
        nav("Dashboard")
        expect(page.get_by_role("link", name=re.compile("Registered machines 1"))).to_be_visible()
        expect(page.get_by_role("link", name=re.compile("Healthy machines 1"))).to_be_visible()
        expect(page.get_by_role("link", name=re.compile("Open alerts 0"))).to_be_visible()
        for title in ("Machine status distribution", "Risk distribution (all predictions)", "Predictions per day", "Torque (Nm)"):
            see(title)
        page.wait_for_load_state("networkidle")
        repeated = {k: v for k, v in Counter(requests).items() if v > 1}
        assert not repeated, repeated
        ok("I", "counts, distributions and trends match the data; no duplicate requests")

        # errors
        page.route("**/api/v1/alerts*", lambda route: route.abort())
        nav("Alerts")
        see("Cannot reach the API.")
        page.unroute("**/api/v1/alerts*")
        button("Try again").click()
        see("Maintenance alerts")
        ok("ERR", "network failure shows a message and retry recovers (network abort simulated in the browser)")

        with db() as s:
            s.execute(text("ALTER TABLE maintenance_alerts RENAME TO alerts_hidden"))
            s.commit()
        try:
            nav("Dashboard")
            see("The database is not available.")
            assert "Traceback" not in page.content() and "alerts_hidden" not in page.content()
        finally:
            with db() as s:
                s.execute(text("ALTER TABLE alerts_hidden RENAME TO maintenance_alerts"))
                s.commit()
        ok("ERR", "real database error gives a safe message")

        page.goto(APP + "/machines/999")
        see("Machine not found.")
        ok("ERR", "missing resource")

        with db() as s:
            s.scalar(select(User).where(User.role == "admin")).password_hash = hash_password(secrets.token_urlsafe(18))
            s.commit()
        page.goto(APP + "/machines")          # reload with a stored, now invalid, login: the first request gets 401
        see("Your login is no longer accepted.")
        ok("ERR", "rejected session returns to the login page")

        login("viewer")
        nav("Machines")
        button("Register machine").click()
        dialog().get_by_label("Machine code").fill("E2E-002")
        dialog().get_by_label("Machine name").fill("Not allowed")
        dialog().get_by_role("button", name="Register").click()
        see("Only an administrator can register or change machines.")
        assert count(Machine) == 1
        ok("ERR", "role refusal (403) is explained and nothing is written")

        # retire (soft delete), as admin again
        with db() as s:
            s.scalar(select(User).where(User.role == "admin")).password_hash = hash_password(PASSWORD)
            s.commit()
        dialog().get_by_role("button", name="Cancel").click()
        button("Sign out").click()
        login()
        nav("Machines")
        page.get_by_role("link", name="View details").click()
        button("Retire").click()
        dialog().get_by_role("button", name="Retire").click()
        see("No machines registered yet.")
        assert one(select(Machine.status)) == "retired" and count(SensorReading) == 2
        ok("B", "retire keeps the history")

        # CORS: the frontend calls the API directly, without the proxy
        button("Sign out").click()
        login(app=CROSS)
        see("Dashboard")
        nav("Alerts")
        page.get_by_label("Alert status").select_option("resolved")
        see("raised a failure alert")
        ok("CORS", "cross-origin login and data from an allowed origin")
        request = urllib.request.Request(f"{API}/api/v1/machines", method="OPTIONS", headers={
            "Origin": "http://not-allowed.example", "Access-Control-Request-Method": "GET"})
        try:
            urllib.request.urlopen(request)
            raise AssertionError("a foreign origin was allowed")
        except urllib.error.HTTPError as error:
            assert "access-control-allow-origin" not in error.headers
        ok("CORS", "preflight from another origin is refused")

        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    main()
