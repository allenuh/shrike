"""One-off expand-only release migration, serialized with a PostgreSQL transaction lock."""

import sys

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from shrike.adapters.persistence.database import Database
from shrike.config import Settings


def main() -> int:
    database = None
    try:
        database = Database(Settings().database_url.get_secret_value())
        with database.engine.begin() as connection:
            if not connection.scalar(text("SELECT pg_try_advisory_xact_lock(628119)")):
                raise ValueError("Migration already active")
            config = Config("alembic.ini")
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        print('{"migration":"completed"}')
        return 0
    except Exception:
        print("Shrike migration refused or failed", file=sys.stderr)
        return 2
    finally:
        if database is not None:
            database.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
