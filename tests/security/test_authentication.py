import asyncio
import secrets
from datetime import UTC, datetime, timedelta

import httpx
import jwt
import pytest
from fastapi import Depends, FastAPI

from app.main import app
from app.security import (
    JWT_ALGORITHM,
    JWT_AUDIENCE,
    JWT_ISSUER,
    get_signing_key,
    issue_demo_token,
    require_role,
)

guarded_app = FastAPI()


@guarded_app.get(
    "/reviewer-only",
    dependencies=[Depends(require_role("reviewer"))],
)
def reviewer_only():
    return {"authorized": True}


@pytest.fixture(autouse=True)
def isolated_signing_key(monkeypatch):
    monkeypatch.setenv(
        "JWT_SECRET",
        secrets.token_hex(32),
    )


def api_get(
    path,
    token=None,
    application=app,
):
    async def execute():
        headers = {}

        if token is not None:
            headers["Authorization"] = f"Bearer {token}"

        transport = httpx.ASGITransport(app=application)

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            return await client.get(
                path,
                headers=headers,
            )

    return asyncio.run(execute())


def make_claims(user_id="member-001"):
    now = datetime.now(UTC)

    return {
        "sub": user_id,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now,
        "exp": now + timedelta(minutes=30),
    }


@pytest.mark.parametrize(
    "user_id,role",
    [
        ("member-001", "member"),
        ("provider-east", "provider"),
        ("reviewer-001", "reviewer"),
        ("admin-001", "admin"),
    ],
)
def test_valid_identity(user_id, role):
    token = issue_demo_token(user_id)

    response = api_get("/v1/me", token)

    assert response.status_code == 200
    assert response.json()["user_id"] == user_id
    assert response.json()["role"] == role


def test_missing_token():
    response = api_get("/v1/me")

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_malformed_token():
    response = api_get("/v1/me", "invalid-token")

    assert response.status_code == 401


@pytest.mark.parametrize(
    "case",
    [
        "expired",
        "wrong_issuer",
        "wrong_audience",
        "missing_subject",
        "missing_expiration",
        "wrong_signature",
        "wrong_algorithm",
    ],
)
def test_invalid_token_claims(case):
    claims = make_claims()
    key = get_signing_key()
    algorithm = JWT_ALGORITHM

    if case == "expired":
        now = datetime.now(UTC)
        claims["iat"] = now - timedelta(hours=1)
        claims["exp"] = now - timedelta(minutes=1)

    elif case == "wrong_issuer":
        claims["iss"] = "untrusted-issuer"

    elif case == "wrong_audience":
        claims["aud"] = "another-api"

    elif case == "missing_subject":
        del claims["sub"]

    elif case == "missing_expiration":
        del claims["exp"]

    elif case == "wrong_signature":
        key = secrets.token_hex(32)

    elif case == "wrong_algorithm":
        algorithm = "HS384"

    token = jwt.encode(
        claims,
        key,
        algorithm=algorithm,
    )

    response = api_get("/v1/me", token)

    assert response.status_code == 401


def test_unknown_user():
    token = issue_demo_token("unknown-user")

    response = api_get("/v1/me", token)

    assert response.status_code == 401


def test_token_role_cannot_override_database_role():
    claims = make_claims("member-001")

    claims["role"] = "admin"

    token = jwt.encode(
        claims,
        get_signing_key(),
        algorithm=JWT_ALGORITHM,
    )

    response = api_get("/v1/me", token)

    assert response.status_code == 200
    assert response.json()["role"] == "member"

    denied = api_get(
        "/reviewer-only",
        token,
        guarded_app,
    )

    assert denied.status_code == 403


def test_reviewer_role_allowed():
    token = issue_demo_token("reviewer-001")

    response = api_get(
        "/reviewer-only",
        token,
        guarded_app,
    )

    assert response.status_code == 200
    assert response.json() == {"authorized": True}


@pytest.mark.parametrize(
    "user_id",
    [
        "member-001",
        "provider-east",
        "admin-001",
    ],
)
def test_non_reviewer_role_denied(user_id):
    token = issue_demo_token(user_id)

    response = api_get(
        "/reviewer-only",
        token,
        guarded_app,
    )

    assert response.status_code == 403
