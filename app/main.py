from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.admin import router as admin_router
from app.identity import router as identity_router
from app.member import router as member_router
from app.provider import router as provider_router
from app.reviewer import router as reviewer_router
from app.reviewer_decisions import router as decision_router

app = FastAPI(
    title="Prior Authorization API",
    description="Healthcare prior authorization service",
    version="0.2.0",
)


@app.get("/health/live", tags=["Health"])
def liveness() -> dict[str, str]:
    return {"status": "ok"}


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    errors = [
        {
            "loc": error["loc"],
            "msg": error["msg"],
            "type": error["type"],
        }
        for error in exc.errors()
    ]

    return JSONResponse(
        status_code=422,
        content={"detail": errors},
    )


app.include_router(identity_router)
app.include_router(provider_router)
app.include_router(member_router)

app.include_router(reviewer_router)

app.include_router(decision_router)

app.include_router(admin_router)
