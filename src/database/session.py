"""Engine and session factory. The connection URL always comes from the environment."""

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import sessionmaker


def url_from_env(env):
    """PM_DATABASE_URL if set, otherwise a URL built from PM_DB_HOST, PORT, NAME, USER and PASSWORD."""
    url = env.get("PM_DATABASE_URL", "").strip()
    host = env.get("PM_DB_HOST", "").strip()
    if url or not host:
        return url
    missing = [k for k in ("PM_DB_NAME", "PM_DB_USER", "PM_DB_PASSWORD") if not env.get(k)]
    if missing:
        raise ValueError(f"PM_DB_HOST is set but these are missing: {', '.join(missing)}")
    return URL.create("postgresql+psycopg", username=env["PM_DB_USER"], password=env["PM_DB_PASSWORD"], host=host,
                      port=int(env.get("PM_DB_PORT") or 5432), database=env["PM_DB_NAME"]).render_as_string(hide_password=False)


def normalise_url(url):
    """Accept the common postgresql:// form and use the psycopg 3 driver for it."""
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def build_engine(url):
    return create_engine(
        normalise_url(url),
        pool_pre_ping=True,             # replace connections the server has dropped
        hide_parameters=True,           # keep values (e.g. password hashes) out of error logs
        connect_args={"connect_timeout": 5, "options": "-c timezone=utc"},
    )


def build_session_factory(engine):
    return sessionmaker(engine, expire_on_commit=False)
