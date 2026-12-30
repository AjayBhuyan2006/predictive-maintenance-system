import pytest
from sqlalchemy.engine import make_url

from database.session import url_from_env

PARTS = {"PM_DB_HOST": "database", "PM_DB_NAME": "pm", "PM_DB_USER": "app", "PM_DB_PASSWORD": "p@ss:w/rd#%"}


def test_url_from_parts_keeps_special_characters():
    url = make_url(url_from_env(PARTS))
    assert (url.host, url.port, url.database, url.username, url.password) == ("database", 5432, "pm", "app", "p@ss:w/rd#%")


def test_full_url_wins_and_missing_parts_are_reported():
    assert url_from_env({**PARTS, "PM_DATABASE_URL": "postgresql://x/y"}) == "postgresql://x/y"
    assert url_from_env({}) == ""
    with pytest.raises(ValueError, match="PM_DB_PASSWORD") as error:
        url_from_env({k: v for k, v in PARTS.items() if k != "PM_DB_PASSWORD"})
    assert "p@ss" not in str(error.value)
