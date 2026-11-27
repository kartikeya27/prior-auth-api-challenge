import os
import subprocess
import sys
from uuid import uuid4

import psycopg
from psycopg import sql

from app.database import engine


def main() -> int:
    source_url = engine.url

    if source_url.host not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise RuntimeError("Only local PostgreSQL servers are supported.")

    if source_url.database != "prior_auth":
        raise RuntimeError("Expected the prior_auth development database.")

    database_name = f"prior_auth_test_{uuid4().hex}"

    admin_url = source_url.set(
        drivername="postgresql",
        database="postgres",
    )

    test_url = source_url.set(
        database=database_name,
    )

    environment = os.environ.copy()

    environment["DATABASE_URL"] = test_url.render_as_string(hide_password=False)

    environment["APP_ENV"] = "test"

    print(
        f"Creating isolated database: {database_name}",
        flush=True,
    )

    with psycopg.connect(
        admin_url.render_as_string(hide_password=False),
        autocommit=True,
    ) as connection:
        connection.execute(
            sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database_name))
        )

        try:
            print(
                "Verifying isolated database configuration...",
                flush=True,
            )

            subprocess.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "from app.database import engine; "
                        "import sys; "
                        "assert engine.url.database == sys.argv[1]"
                    ),
                    database_name,
                ],
                env=environment,
                check=True,
            )

            print(
                "Applying database migrations...",
                flush=True,
            )

            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "alembic",
                    "upgrade",
                    "head",
                ],
                env=environment,
                check=True,
            )

            if os.environ.get("VERIFY_MIGRATIONS") == "1":
                print(
                    "Verifying migration downgrade...",
                    flush=True,
                )

                subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "alembic",
                        "downgrade",
                        "-1",
                    ],
                    env=environment,
                    check=True,
                )

                print(
                    "Reapplying latest migration...",
                    flush=True,
                )

                subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "alembic",
                        "upgrade",
                        "head",
                    ],
                    env=environment,
                    check=True,
                )

            print(
                "Loading synthetic reference data...",
                flush=True,
            )

            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "scripts.seed_data",
                ],
                env=environment,
                check=True,
            )

            print(
                "Executing isolated regression tests...",
                flush=True,
            )

            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    *sys.argv[1:],
                ],
                env=environment,
                check=False,
            )

            return result.returncode

        finally:
            print(
                f"Removing test database: {database_name}",
                flush=True,
            )

            connection.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(
                    sql.Identifier(database_name)
                )
            )

            print(
                "Temporary database removed.",
                flush=True,
            )


if __name__ == "__main__":
    raise SystemExit(main())
