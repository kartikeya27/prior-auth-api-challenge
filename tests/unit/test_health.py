import asyncio

import httpx

from app.main import app


def test_liveness_returns_ok() -> None:
    async def check() -> None:
        transport = httpx.ASGITransport(app=app)

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            response = await client.get("/health/live")

        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    asyncio.run(check())
