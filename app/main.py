from fastapi import FastAPI

app = FastAPI(
    title="Prior Authorization API",
    description="Healthcare prior authorization service",
    version="0.1.0",
)


@app.get("/health/live", tags=["Health"])
def liveness() -> dict[str, str]:
    return {"status": "ok"}
