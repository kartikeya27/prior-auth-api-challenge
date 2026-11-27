from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import engine

router = APIRouter(tags=["Health"])

EXPECTED_REVISION = "6b04a1d2c3e4"


@router.get(
    "/health/ready",
    responses={
        503: {"description": "Service not ready"},
    },
)
def readiness():
    try:
        with engine.connect() as connection:
            revision = connection.scalar(
                text("SELECT version_num FROM alembic_version")
            )

        if revision != EXPECTED_REVISION:
            return JSONResponse(
                status_code=503,
                content={"status": "not_ready"},
            )

    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready"},
        )

    return {"status": "ready"}
