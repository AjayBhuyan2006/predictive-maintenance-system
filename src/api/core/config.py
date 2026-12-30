"""Settings read from environment variables. See .env.example."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from database.models import RISK_LEVELS
from database.session import url_from_env
from ml.model_loader import DEFAULT_MODEL_DIR, PROJECT_ROOT

ENVIRONMENTS = ("development", "testing", "production")
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


@dataclass(frozen=True)
class Settings:
    environment: str = "development"
    log_level: str = "INFO"
    model_dir: Path = DEFAULT_MODEL_DIR
    cors_origins: tuple = ()
    database_url: str = field(default="", repr=False)     # holds the password: never logged
    alert_min_risk_level: str = "HIGH"
    allow_registration: bool = False    # public sign-up (viewer accounts only)

    @classmethod
    def from_env(cls, env=None):
        env = os.environ if env is None else env

        environment = env.get("PM_ENV", "").strip().lower() or "development"
        if environment not in ENVIRONMENTS:
            raise ValueError(f"PM_ENV must be one of {ENVIRONMENTS}, got {environment!r}.")
        log_level = env.get("PM_LOG_LEVEL", "").strip().upper() or "INFO"
        if log_level not in LOG_LEVELS:
            raise ValueError(f"PM_LOG_LEVEL must be one of {LOG_LEVELS}, got {log_level!r}.")

        raw_dir = env.get("PM_MODEL_DIR", "").strip()
        model_dir = Path(raw_dir) if raw_dir else DEFAULT_MODEL_DIR
        if not model_dir.is_absolute():
            model_dir = PROJECT_ROOT / model_dir

        min_risk = env.get("PM_ALERT_MIN_RISK_LEVEL", "").strip().upper() or "HIGH"
        if min_risk not in RISK_LEVELS:
            raise ValueError(f"PM_ALERT_MIN_RISK_LEVEL must be one of {RISK_LEVELS}, got {min_risk!r}.")

        origins = tuple(o.strip() for o in env.get("PM_CORS_ORIGINS", "").split(",") if o.strip())
        allow_registration = env.get("PM_ALLOW_REGISTRATION", "").strip().lower() == "true"
        return cls(environment, log_level, model_dir, origins, url_from_env(env), min_risk, allow_registration)
