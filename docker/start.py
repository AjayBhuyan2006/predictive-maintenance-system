"""Container start: wait for PostgreSQL, apply migrations, check the model, then run the API."""

import os
import subprocess
import sys
import time

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from database.session import build_engine, url_from_env
from ml import load_model


def fail(message):
    sys.exit(f"STARTUP FAILED: {message}")


def wait_for_database(url, seconds):
    engine = build_engine(url)
    deadline = time.monotonic() + seconds
    attempt = 0
    while True:
        attempt += 1
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            print(f"Database reachable (attempt {attempt})", flush=True)
            engine.dispose()
            return
        except OperationalError as error:
            # Only the first line of the driver message: it names host and user, never the password.
            reason = str(error.orig).strip().splitlines()[0]
            if time.monotonic() > deadline:
                fail(f"database not reachable after {seconds} s: {reason}")
            print(f"Waiting for the database (attempt {attempt}): {reason}", flush=True)
            time.sleep(min(attempt, 5))


def main():
    try:
        url = url_from_env(os.environ)
    except ValueError as error:
        fail(error)
    if not url:
        fail("no database configured (set PM_DB_HOST or PM_DATABASE_URL)")
    try:
        model = load_model(os.environ.get("PM_MODEL_DIR") or "/app/artifacts/production")
    except Exception as error:
        fail(f"model could not be loaded: {type(error).__name__}: {error}")
    print(f"Model {model.version} loaded", flush=True)

    wait_for_database(url, int(os.environ.get("PM_DB_WAIT_SECONDS", "60")))
    if os.environ.get("PM_RUN_MIGRATIONS", "true").lower() == "true":
        # "upgrade" only applies new migrations; it never resets data.
        if subprocess.run(["alembic", "upgrade", "head"]).returncode:
            fail("database migration failed (see above)")
        print("Database schema is up to date", flush=True)

    # exec, so that Uvicorn receives the container's stop signal directly.
    os.execvp("uvicorn", ["uvicorn", "api.main:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", os.environ.get("PORT", "8000"),
                          "--no-access-log",
                          # Trust the client address from the reverse proxy only where configured (Compose does).
                          "--forwarded-allow-ips", os.environ.get("PM_FORWARDED_ALLOW_IPS", "127.0.0.1")])


if __name__ == "__main__":
    main()
