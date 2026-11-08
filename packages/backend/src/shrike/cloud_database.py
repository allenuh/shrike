"""Manually invoked one-time database credential/bootstrap task. Never runs at startup."""

import json
import os
import secrets
import sys
from typing import Any

from sqlalchemy.engine import URL

from shrike.adapters.aws import client

ROLES = {
    "api": "shrike_api",
    "worker": "shrike_worker",
    "dispatcher": "shrike_dispatcher",
    "migration": "shrike_migration",
}


def bootstrap(sm: Any, connect: Any, config: dict[str, str]) -> None:
    host, region = config["SHRIKE_DATABASE_HOST"], config["AWS_REGION"]
    if not host.endswith(f".{region}.rds.amazonaws.com"):
        raise ValueError("Invalid database host")
    master = json.loads(
        sm.get_secret_value(SecretId=config["RDS_MASTER_SECRET_ARN"])["SecretString"]
    )
    credentials = {}
    for service, role in ROLES.items():
        arn = config["DATABASE_" + service.upper() + "_SECRET_ARN"]
        try:
            value = sm.get_secret_value(SecretId=arn)["SecretString"]
        except Exception as exc:
            if (
                getattr(exc, "response", {}).get("Error", {}).get("Code")
                != "ResourceNotFoundException"
            ):
                raise
            value = URL.create(
                "postgresql+psycopg",
                username=role,
                password=secrets.token_urlsafe(48),
                host=host,
                port=5432,
                database="shrike",
                query={"sslmode": "verify-full", "sslrootcert": "/etc/ssl/certs/shrike-rds.crt"},
            ).render_as_string(hide_password=False)
            # Persist before DDL. A crash resumes with the same credential, never rotates it.
            sm.put_secret_value(SecretId=arn, SecretString=value)
        from sqlalchemy.engine import make_url

        url = make_url(value)
        if (
            url.host != host
            or url.username != role
            or url.database != "shrike"
            or not url.password
            or url.drivername != "postgresql+psycopg"
            or url.port != 5432
            or dict(url.query)
            != {"sslmode": "verify-full", "sslrootcert": "/etc/ssl/certs/shrike-rds.crt"}
        ):
            raise ValueError("Bootstrap credential mismatch")
        credentials[service] = url.password
    from psycopg import sql

    with (
        connect(
            host=host,
            port=5432,
            dbname="shrike",
            user=master["username"],
            password=master["password"],
            sslmode="verify-full",
            sslrootcert="/etc/ssl/certs/shrike-rds.crt",
            connect_timeout=5,
        ) as connection,
        connection.cursor() as cursor,
    ):
        for service, role in ROLES.items():
            cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,))
            if cursor.fetchone() is None:
                cursor.execute(
                    sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                        sql.Identifier(role), sql.Literal(credentials[service])
                    )
                )
            cursor.execute(
                sql.SQL("GRANT CONNECT ON DATABASE shrike TO {}").format(sql.Identifier(role))
            )
        cursor.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        cursor.execute("GRANT USAGE, CREATE ON SCHEMA public TO shrike_migration")
        # PostgreSQL 16+ role creators get ADMIN but not INHERIT/SET membership.
        # Default privileges and grants on existing tables require ownership membership.
        cursor.execute(
            sql.SQL("GRANT shrike_migration TO {} WITH INHERIT TRUE, SET FALSE").format(
                sql.Identifier(master["username"])
            )
        )
        for role in (ROLES["api"], ROLES["worker"], ROLES["dispatcher"]):
            cursor.execute(
                sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(role))
            )
            cursor.execute(
                sql.SQL(
                    "ALTER DEFAULT PRIVILEGES FOR ROLE shrike_migration IN SCHEMA public "
                    "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}"
                ).format(sql.Identifier(role))
            )
            cursor.execute(
                sql.SQL(
                    "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}"
                ).format(sql.Identifier(role))
            )


def main() -> int:
    if os.environ.get("SHRIKE_BOOTSTRAP_DATABASE") != "explicitly-approved":
        print("Shrike database bootstrap refused", file=sys.stderr)
        return 2
    try:
        import psycopg

        bootstrap(
            client("secretsmanager", os.environ["AWS_REGION"]), psycopg.connect, dict(os.environ)
        )
        print('{"bootstrap":"completed"}')
        return 0
    except Exception:
        print("Shrike database bootstrap failed; inspect sanitized task status", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
