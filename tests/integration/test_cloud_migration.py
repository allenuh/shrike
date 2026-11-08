from types import SimpleNamespace

import pytest
from pydantic import SecretStr
from sqlalchemy import text

from shrike import migrate
from shrike.adapters.persistence.database import Database


def test_release_migration_refuses_concurrent_owner_and_retries_after_unlock(
    database: Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The fixture is an isolated, already migrated database. Re-running head is safe.
    url = database.engine.url.render_as_string(hide_password=False)
    monkeypatch.setattr(migrate, "Settings", lambda: SimpleNamespace(database_url=SecretStr(url)))
    with database.engine.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(628119)"))
        assert migrate.main() == 2
    assert migrate.main() == 0
