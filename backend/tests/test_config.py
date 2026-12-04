from sqlalchemy import make_url

from app.core.config import Settings
from app.services.bootstrap import bootstrap_owner_from_env, owner_exists


def test_password_with_special_characters_builds_a_valid_address():
    settings = Settings(
        database_url=None, postgres_host="db", postgres_password="p@ss:w/rd#1?", environment="development"
    )
    url = make_url(settings.sqlalchemy_url.render_as_string(hide_password=False))
    assert url.host == "db"
    assert url.password == "p@ss:w/rd#1?"
    assert url.database == "nirikshak"


def test_full_database_url_still_supported():
    settings = Settings(database_url="postgresql+asyncpg://u:p@h:5433/d")
    assert settings.sqlalchemy_url == "postgresql+asyncpg://u:p@h:5433/d"


async def test_weak_owner_password_does_not_crash(db, monkeypatch):
    from app.core import config

    weak = Settings(owner_email="owner@example.com", owner_password="onlyletters")
    weak.validate_for_runtime()
    monkeypatch.setattr(config, "get_settings", lambda: weak)
    monkeypatch.setattr("app.services.bootstrap.get_settings", lambda: weak)
    await bootstrap_owner_from_env(db)  # logs an error instead of raising
    assert not await owner_exists(db)
