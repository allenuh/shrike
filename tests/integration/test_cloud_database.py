"""Bootstrap roles on disposable PostgreSQL using a non-superuser database owner."""

import json
from typing import Any
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from sqlalchemy.engine import make_url

from shrike.adapters.persistence.database import Database
from shrike.cloud_database import ROLES, bootstrap


def test_database_bootstrap_and_default_privileges_with_non_superuser_owner(
    database: Database,
) -> None:
    admin_url = database.engine.url
    # The test runner owns this entire ephemeral server. Never connect to a real RDS host.
    assert admin_url.host in {"localhost", "127.0.0.1"}
    owner = "shrike_bootstrap_" + uuid4().hex
    master = {"username": owner, "password": "synthetic-offline-owner-password"}
    values = {"master": json.dumps(master)}

    class Missing(Exception):
        response = {"Error": {"Code": "ResourceNotFoundException"}}

    class Secrets:
        def get_secret_value(self, SecretId: str) -> dict[str, str]:
            if SecretId not in values:
                raise Missing
            return {"SecretString": values[SecretId]}

        def put_secret_value(self, SecretId: str, SecretString: str) -> None:
            values[SecretId] = SecretString

    def connect(**kwargs: Any) -> Any:
        assert kwargs["sslmode"] == "verify-full"
        return psycopg.connect(
            host=admin_url.host,
            port=admin_url.port,
            dbname="shrike",
            user=owner,
            password=master["password"],
        )

    config = {
        "SHRIKE_DATABASE_HOST": "synthetic.us-east-1.rds.amazonaws.com",
        "AWS_REGION": "us-east-1",
        "RDS_MASTER_SECRET_ARN": "master",
        **{"DATABASE_" + service.upper() + "_SECRET_ARN": service for service in ROLES},
    }
    with psycopg.connect(
        host=admin_url.host,
        port=admin_url.port,
        dbname=admin_url.database,
        user=admin_url.username,
        autocommit=True,
    ) as admin:
        admin.execute(sql.SQL("CREATE ROLE {} LOGIN CREATEROLE").format(sql.Identifier(owner)))
        try:
            admin.execute(sql.SQL("CREATE DATABASE shrike OWNER {}").format(sql.Identifier(owner)))
            try:
                bootstrap(Secrets(), connect, config)
                bootstrap(Secrets(), connect, config)
                for service in ("migration", "api", "worker", "dispatcher"):
                    role_url = make_url(values[service])
                    with psycopg.connect(
                        host=admin_url.host,
                        port=admin_url.port,
                        dbname="shrike",
                        user=role_url.username,
                        password=role_url.password,
                    ) as connection:
                        if service == "migration":
                            connection.execute("CREATE TABLE shrike_privilege_probe (id integer)")
                        else:
                            connection.execute("INSERT INTO shrike_privilege_probe VALUES (1)")
                            count = connection.execute(
                                "SELECT count(*) FROM shrike_privilege_probe"
                            ).fetchone()
                            assert count is not None and count[0] >= 1
                    if service != "migration":
                        with (
                            psycopg.connect(
                                host=admin_url.host,
                                port=admin_url.port,
                                dbname="shrike",
                                user=role_url.username,
                                password=role_url.password,
                            ) as denied,
                            pytest.raises(psycopg.errors.InsufficientPrivilege),
                        ):
                            denied.execute("CREATE TABLE forbidden_schema_write (id integer)")
            finally:
                admin.execute("DROP DATABASE shrike WITH (FORCE)")
        finally:
            for role in (*ROLES.values(), owner):
                admin.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role)))
