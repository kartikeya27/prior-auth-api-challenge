import asyncio
import json
import logging
import secrets
from datetime import date
from uuid import UUID

import httpx
import pytest

from app import provider
from app.main import app
from app.security import issue_demo_token


@pytest.fixture(autouse=True)
def configure_test_environment(monkeypatch, caplog):
    monkeypatch.setenv(
        "JWT_SECRET",
        secrets.token_hex(32),
    )

    monkeypatch.setattr(
        provider,
        "local_today",
        lambda timezone_name: date(2027, 1, 1),
    )

    caplog.set_level(
        logging.INFO,
        logger="uvicorn.error",
    )


def api_call(
    method,
    path,
    user_id=None,
    body=None,
    headers=None,
):
    async def execute():
        request_headers = dict(headers or {})

        if user_id is not None:
            token = issue_demo_token(user_id)

            request_headers["Authorization"] = f"Bearer {token}"

        transport = httpx.ASGITransport(
            app=app,
            raise_app_exceptions=False,
        )

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            return await client.request(
                method,
                path,
                headers=request_headers,
                json=body,
            )

    return asyncio.run(execute())


def submission_payload(**changes):
    payload = {
        "member_id": 1,
        "diagnosis_code": "M25.561",
        "service_date": "2027-01-10",
        "clinical_note": "Synthetic confidential note",
        "procedures": [
            {
                "code_system": "CPT",
                "procedure_code": "97110",
                "units": 6,
            }
        ],
    }

    payload.update(changes)

    return payload


def matching_event(caplog, request_id):
    for record in caplog.records:
        try:
            event = json.loads(record.getMessage())

        except (ValueError, TypeError):
            continue

        if not isinstance(event, dict):
            continue

        if (
            event.get("event") == "http_request"
            and event.get("request_id") == request_id
        ):
            return event

    pytest.fail(f"No operational log for {request_id}")


def test_request_id_matches_log(caplog):
    response = api_call(
        "GET",
        "/health/live",
    )

    assert response.status_code == 200

    request_id = response.headers["X-Request-ID"]

    UUID(request_id)

    event = matching_event(
        caplog,
        request_id,
    )

    assert event["route"] == "/health/live"
    assert event["method"] == "GET"
    assert event["status_code"] == 200
    assert event["duration_ms"] >= 0
    assert event["error_code"] is None


def test_request_ids_unique_and_server_generated():
    headers = {"X-Request-ID": "untrusted-client-id"}

    first = api_call(
        "GET",
        "/health/live",
        headers=headers,
    )

    second = api_call(
        "GET",
        "/health/live",
        headers=headers,
    )

    first_id = first.headers["X-Request-ID"]
    second_id = second.headers["X-Request-ID"]

    UUID(first_id)
    UUID(second_id)

    assert first_id != second_id
    assert first_id != "untrusted-client-id"


def test_sensitive_responses_are_not_cacheable():
    response = api_call(
        "GET",
        "/v1/me",
        "provider-east",
    )

    assert response.status_code == 200

    assert response.headers["Cache-Control"] == "no-store"


def test_coverage_rejection_is_traceable(caplog):
    response = api_call(
        "POST",
        "/v1/provider/requests",
        "provider-east",
        submission_payload(member_id=3),
    )

    assert response.status_code == 422

    assert response.json()["detail"]["code"] == "COVERAGE_INACTIVE"

    event = matching_event(
        caplog,
        response.headers["X-Request-ID"],
    )

    assert event["status_code"] == 422
    assert event["error_code"] == "COVERAGE_INACTIVE"

    assert "Synthetic confidential note" not in caplog.text


def test_schema_validation_does_not_log_input(caplog):
    secret = "SYNTHETIC_SECRET_INPUT_987"

    response = api_call(
        "POST",
        "/v1/provider/requests",
        "provider-east",
        submission_payload(
            diagnosis_code="INVALID",
            clinical_note=secret,
            unexpected=secret,
        ),
    )

    assert response.status_code == 422

    assert secret not in response.text
    assert secret not in caplog.text

    event = matching_event(
        caplog,
        response.headers["X-Request-ID"],
    )

    assert event["error_code"] == "VALIDATION_ERROR"


def test_unexpected_field_name_not_disclosed(caplog):
    secret = "SYNTHETIC_PRIVATE_FIELD_987"

    response = api_call(
        "POST",
        "/v1/provider/requests",
        "provider-east",
        submission_payload(**{secret: "synthetic-value"}),
    )

    assert response.status_code == 422

    assert secret not in response.text
    assert secret not in caplog.text


@pytest.mark.parametrize(
    "user_id,status,code",
    [
        (
            None,
            401,
            "AUTHENTICATION_REQUIRED",
        ),
        (
            "member-001",
            403,
            "ACCESS_DENIED",
        ),
    ],
)
def test_authentication_failures_are_traceable(
    caplog,
    user_id,
    status,
    code,
):
    response = api_call(
        "POST",
        "/v1/provider/requests",
        user_id,
        submission_payload(),
    )

    assert response.status_code == status

    event = matching_event(
        caplog,
        response.headers["X-Request-ID"],
    )

    assert event["status_code"] == status
    assert event["error_code"] == code


def test_logs_use_route_template_not_actual_path(caplog):
    response = api_call(
        "GET",
        "/v1/member/requests/-987654321",
        "member-001",
    )

    assert response.status_code == 404

    event = matching_event(
        caplog,
        response.headers["X-Request-ID"],
    )

    assert event["route"] == ("/v1/member/requests/{request_id}")

    assert "-987654321" not in json.dumps(event)


def test_tokens_and_query_values_not_logged(caplog):
    token = issue_demo_token("provider-east")
    marker = "SYNTHETIC_QUERY_VALUE_987"

    response = api_call(
        "GET",
        f"/v1/me?diagnostic={marker}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    event = matching_event(
        caplog,
        response.headers["X-Request-ID"],
    )

    serialized = json.dumps(event)

    assert token not in serialized
    assert marker not in serialized


def test_internal_failure_returns_safe_error(
    monkeypatch,
    caplog,
):
    secret = "SYNTHETIC_DATABASE_SECRET_987"

    def fail_database_session():
        raise RuntimeError(secret)

    monkeypatch.setattr(
        provider,
        "SessionLocal",
        fail_database_session,
    )

    response = api_call(
        "POST",
        "/v1/provider/requests",
        "provider-east",
        submission_payload(),
    )

    assert response.status_code == 500

    result = response.json()["detail"]

    assert result["code"] == "INTERNAL_ERROR"

    assert result["request_id"] == (response.headers["X-Request-ID"])

    assert secret not in response.text
    assert secret not in caplog.text

    event = matching_event(
        caplog,
        result["request_id"],
    )

    assert event["status_code"] == 500
    assert event["error_code"] == "INTERNAL_ERROR"
    assert event["exception_type"] == "RuntimeError"
