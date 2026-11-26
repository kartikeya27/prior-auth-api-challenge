from fastapi import FastAPI

from app.identity import router as identity_router

app = FastAPI(
    title="Prior Authorization API",
    description="Healthcare prior authorization service",
    version="0.1.0",
)


@app.get("/health/live", tags=["Health"])
def liveness() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(identity_router)
