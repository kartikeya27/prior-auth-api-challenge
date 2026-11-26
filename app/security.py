import os
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)

from app.database import SessionLocal
from app.models import User

JWT_ALGORITHM = "HS256"
JWT_ISSUER = "prior-auth-demo-identity"
JWT_AUDIENCE = "prior-auth-api"

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    user_id: str
    role: str
    member_id: int | None
    practice_id: int | None


def get_signing_key() -> str:
    secret = os.environ.get("JWT_SECRET", "")

    if len(secret.encode()) < 32:
        raise RuntimeError("JWT_SECRET must contain at least 32 bytes")

    return secret


def issue_demo_token(user_id: str) -> str:
    now = datetime.now(UTC)

    claims = {
        "sub": user_id,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now,
        "exp": now + timedelta(minutes=30),
    }

    return jwt.encode(
        claims,
        get_signing_key(),
        algorithm=JWT_ALGORITHM,
    )


def authentication_error() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Invalid or missing authentication credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
) -> Principal:
    if credentials is None:
        raise authentication_error()

    try:
        claims = jwt.decode(
            credentials.credentials,
            get_signing_key(),
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
            options={
                "require": [
                    "sub",
                    "iss",
                    "aud",
                    "iat",
                    "exp",
                ]
            },
        )
    except jwt.InvalidTokenError:
        raise authentication_error() from None

    user_id = claims["sub"]

    if not isinstance(user_id, str) or not user_id:
        raise authentication_error()

    with SessionLocal() as session:
        user = session.get(User, user_id)

        if user is None:
            raise authentication_error()

        return Principal(
            user_id=user.id,
            role=user.role,
            member_id=user.member_id,
            practice_id=user.practice_id,
        )


CurrentUser = Annotated[
    Principal,
    Depends(get_current_user),
]


def require_role(
    *allowed_roles: str,
) -> Callable[..., Principal]:
    def authorize(
        principal: CurrentUser,
    ) -> Principal:
        if principal.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail="Insufficient permissions",
            )

        return principal

    return authorize
