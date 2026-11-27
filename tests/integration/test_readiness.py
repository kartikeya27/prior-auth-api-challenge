import asyncio
from unittest.mock import MagicMock

import httpx
from sqlalchemy.exc import OperationalError

from app import health
from app.main import app


def get_readiness():
    async def execute():
        transport = httpx.ASGITransport(app=app)

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            return await client.get("/health/ready")

    return asyncio.run(execute())


def test_readiness_with_healthy_database():
    response = get_readiness()

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_readiness_with_unavailable_database(monkeypatch):
    def unavailable():
        raise OperationalError(
            None,
            None,
            RuntimeError("Synthetic confidential database error"),
        )

    monkeypatch.setattr(
        health.engine,
        "connect",
        unavailable,
    )

    response = get_readiness()

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready"}
    assert "confidential" not in response.text


def test_readiness_with_incorrect_migration(monkeypatch):
    fake_engine = MagicMock()

    connection = fake_engine.connect.return_value.__enter__.return_value

    connection.scalar.return_value = "outdated_revision"

    monkeypatch.setattr(
        health,
        "engine",
        fake_engine,
    )

    response = get_readiness()

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready"}
