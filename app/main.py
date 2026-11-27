from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException

from app.admin import router as admin_router
from app.health import router as health_router
from app.identity import router as identity_router
from app.member import router as member_router
from app.observability import (
    RequestObservabilityMiddleware,
    safe_http_exception_handler,
    safe_validation_exception_handler,
)
from app.provider import router as provider_router
from app.reviewer import router as reviewer_router
from app.reviewer_decisions import router as decision_router

app = FastAPI(
    title="Prior Authorization API",
    description="Healthcare prior authorization service",
    version="0.3.0",
)

app.add_middleware(RequestObservabilityMiddleware)

app.add_exception_handler(
    HTTPException,
    safe_http_exception_handler,
)

app.add_exception_handler(
    RequestValidationError,
    safe_validation_exception_handler,
)


@app.get("/health/live", tags=["Health"])
def liveness() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(identity_router)
app.include_router(provider_router)
app.include_router(member_router)
app.include_router(reviewer_router)
app.include_router(decision_router)
app.include_router(admin_router)

app.include_router(health_router)
