import secrets
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import DBAPIError

from app.database import engine

GRANTS_FILE = (
    Path(__file__).resolve().parents[2] / "deploy" / "postgres" / "runtime_grants.sql"
)


def test_independent_runtime_login():
    suffix = uuid4().hex

    group = f"runtime_group_{suffix}"
    login = f"runtime_login_{suffix}"
    password = secrets.token_hex(32)

    quote = engine.dialect.identifier_preparer.quote_identifier

    quoted_group = quote(group)
    quoted_login = quote(login)

    with engine.begin() as owner:
        owner.exec_driver_sql(f"CREATE ROLE {quoted_group} NOLOGIN")

        owner.exec_driver_sql(
            f"CREATE ROLE {quoted_login} "
            f"LOGIN PASSWORD '{password}' "
            "INHERIT NOSUPERUSER NOCREATEDB "
            "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
        )

        grants = GRANTS_FILE.read_text().replace(
            "prior_auth_runtime",
            quoted_group,
        )

        for statement in grants.split(";"):
            if statement.strip():
                owner.exec_driver_sql(statement)

        owner.exec_driver_sql(f"GRANT {quoted_group} TO {quoted_login}")

    runtime_engine = None

    try:
        runtime_engine = create_engine(
            engine.url.set(
                username=login,
                password=password,
            ),
            pool_pre_ping=True,
        )

        with runtime_engine.connect() as connection:
            identity = connection.exec_driver_sql(
                "SELECT current_user, session_user"
            ).one()

            assert tuple(identity) == (login, login)

            privileges = connection.exec_driver_sql(
                """
                SELECT
                    rolsuper,
                    rolcreatedb,
                    rolcreaterole,
                    rolreplication,
                    rolbypassrls
                FROM pg_roles
                WHERE rolname = current_user
                """
            ).one()

            assert not any(privileges)

            revision = connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar_one()

            assert revision == "6b04a1d2c3e4"

            permissions = connection.exec_driver_sql(
                """
                SELECT
                    has_table_privilege(
                        current_user,
                        'public.audit_events',
                        'SELECT'
                    ),
                    has_table_privilege(
                        current_user,
                        'public.audit_events',
                        'INSERT'
                    ),
                    has_table_privilege(
                        current_user,
                        'public.audit_events',
                        'UPDATE'
                    ),
                    has_table_privilege(
                        current_user,
                        'public.audit_events',
                        'DELETE'
                    )
                """
            ).one()

            assert tuple(permissions) == (
                True,
                True,
                False,
                False,
            )

            with pytest.raises(DBAPIError) as caught, connection.begin_nested():
                connection.exec_driver_sql(
                    "UPDATE audit_events SET action = 'modified'"
                )

            assert caught.value.orig.sqlstate == "42501"

    finally:
        if runtime_engine is not None:
            runtime_engine.dispose()

        with engine.begin() as owner:
            owner.exec_driver_sql(f"DROP OWNED BY {quoted_login}, {quoted_group}")

            owner.exec_driver_sql(f"DROP ROLE {quoted_login}, {quoted_group}")
