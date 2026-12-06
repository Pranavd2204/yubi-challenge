from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from src.core.config import get_settings
from src.main import create_app
from src.models.db import Base
from src.persistence.database import configure_database
from src.policy_engine.loader import sync_policies_to_db


@pytest.fixture()
def test_db_url(tmp_path: Path) -> str:
    db_file = tmp_path / "test_voice_safety.db"
    return f"sqlite:///{db_file.as_posix()}"


@pytest.fixture()
def db_session(test_db_url: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATABASE_URL", test_db_url)
    monkeypatch.setenv("CELERY_TASK_ALWAYS_EAGER", "true")
    monkeypatch.setenv("AI_PROVIDER_MODE", "fallback")
    monkeypatch.setenv("REQUIRE_API_KEY", "false")
    get_settings.cache_clear()

    engine = configure_database(test_db_url)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    SessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    session = SessionLocal()
    sync_policies_to_db(session)
    try:
        yield session
    finally:
        session.close()
        engine.dispose()
        get_settings.cache_clear()


@pytest.fixture()
def client(test_db_url: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATABASE_URL", test_db_url)
    monkeypatch.setenv("CELERY_TASK_ALWAYS_EAGER", "true")
    monkeypatch.setenv("AI_PROVIDER_MODE", "fallback")
    monkeypatch.setenv("REQUIRE_API_KEY", "false")
    get_settings.cache_clear()

    engine = configure_database(test_db_url)
    Base.metadata.create_all(bind=engine)

    app = create_app()
    with TestClient(app) as tc:
        yield tc

    engine.dispose()
    get_settings.cache_clear()
