import os

from alembic import context
from dotenv import load_dotenv

from database.models import Base
from database.session import build_engine, url_from_env

load_dotenv()       # .env in the current folder; existing environment variables win
url = context.config.attributes.get("url") or url_from_env(os.environ)
if not url:
    raise SystemExit("PM_DATABASE_URL is not set (see .env.example).")

if context.is_offline_mode():
    raise SystemExit("Offline (--sql) mode is not supported.")

engine = build_engine(url)
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
