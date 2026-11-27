import os
import re

import pytest
from sqlalchemy import text


def pytest_sessionstart(session):
    from app.database import engine

    database_name = engine.url.database or ""

    if os.environ.get("APP_ENV") != "test" or not re.fullmatch(
        r"prior_auth_test_[0-9a-f]{32}",
        database_name,
    ):
        pytest.exit(
            "Unsafe test database configuration. Run: python -m scripts.run_tests",
            returncode=2,
        )

    with engine.connect() as connection:
        actual_database = connection.scalar(text("SELECT current_database()"))

    if actual_database != database_name:
        pytest.exit(
            "Unexpected PostgreSQL database.",
            returncode=2,
        )
