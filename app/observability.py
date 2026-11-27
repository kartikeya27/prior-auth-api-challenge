import json
import logging
from time import perf_counter
from uuid import uuid4

from fastapi import Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("uvicorn.error")

SAFE_ERROR_CODES = {
    "PATIENT_NOT_LINKED",
    "SERVICE_DATE_IN_PAST",
    "SERVICE_DATE_TOO_FAR",
    "COVERAGE_INACTIVE",
    "REVIEWER_CONFLICT_OF_INTEREST",
    "REQUEST_NOT_AVAILABLE",
    "INCOMPLETE_PROCEDURE_DECISIONS",
    "DECISION_ALREADY_FINAL",
    "REQUEST_NOT_REASSIGNABLE",
    "INVALID_REVIEWER",
    "REVIEWER_ALREADY_ASSIGNED",
}

STATUS_ERROR_CODES = {
    400: "BAD_REQUEST",
    401: "AUTHENTICATION_REQUIRED",
    403: "ACCESS_DENIED",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "STATE_CONFLICT",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    500: "INTERNAL_ERROR",
}


async def safe_http_exception_handler(
    request: Request,
    exc: HTTPException,
):
    code = None

    if isinstance(exc.detail, dict):
        candidate = exc.detail.get("code")

        if isinstance(candidate, str) and candidate in SAFE_ERROR_CODES:
            code = candidate

    request.state.error_code = code or STATUS_ERROR_CODES.get(
        exc.status_code,
        "HTTP_ERROR",
    )

    return await http_exception_handler(
        request,
        exc,
    )


async def safe_validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    request.state.error_code = "VALIDATION_ERROR"

    errors = []

    for error in exc.errors():
        location = list(error["loc"])

        if error["type"] == "extra_forbidden":
            location = location[:-1] + ["<unexpected field>"]

        errors.append(
            {
                "loc": location,
                "msg": error["msg"],
                "type": error["type"],
            }
        )

    return JSONResponse(
        status_code=422,
        content={"detail": errors},
    )


class RequestObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next,
    ):
        request_id = str(uuid4())

        request.state.request_id = request_id
        request.state.error_code = None

        started = perf_counter()

        exception_type = None

        try:
            response = await call_next(request)

        # Application boundary: sanitize unexpected request failures.
        except Exception as exc:  # noqa: BLE001
            exception_type = type(exc).__name__

            request.state.error_code = "INTERNAL_ERROR"

            response = JSONResponse(
                status_code=500,
                content={
                    "detail": {
                        "code": "INTERNAL_ERROR",
                        "message": (
                            "An unexpected error occurred. "
                            "Contact support with the request ID."
                        ),
                        "request_id": request_id,
                    }
                },
            )

        duration_ms = round(
            (perf_counter() - started) * 1000,
            2,
        )

        route = request.scope.get("route")

        route_template = getattr(
            route,
            "path",
            "unmatched",
        )

        method = request.method

        if method not in {
            "GET",
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
            "HEAD",
            "OPTIONS",
        }:
            method = "OTHER"

        response.headers["X-Request-ID"] = request_id

        response.headers["Cache-Control"] = "no-store"

        event = {
            "event": "http_request",
            "request_id": request_id,
            "method": method,
            "route": route_template,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
            "error_code": (
                request.state.error_code or STATUS_ERROR_CODES.get(response.status_code)
            ),
        }

        if exception_type is not None:
            event["exception_type"] = exception_type

        level = logging.ERROR if response.status_code >= 500 else logging.INFO

        logger.log(
            level,
            json.dumps(
                event,
                sort_keys=True,
            ),
        )

        return response
