"""Exercise documented migration/seed/API setup on a runner-owned demo database."""

import sys

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from shrike.adapters.persistence.database import Database
from shrike_api.main import create_app
from shrike_api.seed import main as seed


def test_migrate_seed_twice_and_read_scoped_demo_api(
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # database is provided only by the unique disposable-container test runner.
    url = database.engine.url
    assert url.database is not None
    assert url.host in {"127.0.0.1", "localhost"} and url.database.startswith("shrike_test_")
    admin = create_engine(url, isolation_level="AUTOCOMMIT", hide_parameters=True)
    demo = Database(url.set(database="shrike_demo").render_as_string(hide_password=False))
    created = False
    try:
        with admin.connect() as connection:
            connection.execute(text("CREATE DATABASE shrike_demo"))
        created = True
        monkeypatch.setenv("DATABASE_URL", demo.engine.url.render_as_string(hide_password=False))
        monkeypatch.setenv("APP_ENV", "development")
        monkeypatch.setenv("AI_PROVIDER", "mock")
        monkeypatch.setenv("GITHUB_MODE", "disabled")
        monkeypatch.setenv("GITHUB_WEBHOOKS_ENABLED", "false")
        monkeypatch.setenv("GITHUB_USER_AUTH_ENABLED", "false")
        monkeypatch.setenv("ENABLE_DEV_AUTH", "true")
        token = "synthetic-quickstart-development-token-0001"
        monkeypatch.setenv("DEV_AUTH_TOKEN", token)
        monkeypatch.setenv("DEV_REPOSITORY_GRANTS", "710001:810001")
        with demo.engine.begin() as connection:
            config = Config("alembic.ini")
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            command.check(config)
        monkeypatch.setattr(sys, "argv", ["shrike_api.seed", "--confirm-development"])
        seed()
        seed()
        output = capsys.readouterr().out
        assert "Synthetic demo data inserted" in output
        assert "Synthetic demo data already present" in output
        assert token not in output
        with TestClient(create_app()) as client:
            assert client.get("/health/ready").status_code == 200
            assert client.get("/v1/repositories").status_code == 401
            response = client.get("/v1/repositories", headers={"Authorization": "Bearer " + token})
            assert response.status_code == 200 and len(response.json()["items"]) == 1
    finally:
        demo.dispose()
        if created:
            with admin.connect() as connection:
                connection.execute(text("DROP DATABASE shrike_demo WITH (FORCE)"))
        admin.dispose()
