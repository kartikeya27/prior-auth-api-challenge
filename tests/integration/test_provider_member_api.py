import asyncio
import secrets
from datetime import UTC, date, datetime

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app import member, provider
from app.database import engine
from app.date_rules import local_today
from app.main import app
from app.models import (
    AuditEvent,
    AuthorizationProcedure,
    AuthorizationRequest,
)
from app.security import issue_demo_token


@pytest.fixture
def database(monkeypatch):
    monkeypatch.setenv(
        "JWT_SECRET",
        secrets.token_hex(32),
    )

    with engine.connect() as connection:
        transaction = connection.begin()

        factory = sessionmaker(
            bind=connection,
            expire_on_commit=False,
            autoflush=False,
            join_transaction_mode="create_savepoint",
        )

        monkeypatch.setattr(
            provider,
            "SessionLocal",
            factory,
        )

        monkeypatch.setattr(
            member,
            "SessionLocal",
            factory,
        )

        monkeypatch.setattr(
            provider,
            "local_today",
            lambda timezone_name: date(2027, 1, 1),
        )

        try:
            yield factory
        finally:
            transaction.rollback()


def payload(**overrides):
    values = {
        "member_id": 1,
        "diagnosis_code": "M25.561",
        "service_date": "2027-01-10",
        "clinical_note": "Synthetic clinical note",
        "procedures": [
            {
                "code_system": "CPT",
                "procedure_code": "97110",
                "units": 6,
            },
            {
                "code_system": "HCPCS",
                "procedure_code": "E0114",
                "units": 1,
            },
        ],
    }

    values.update(overrides)

    return values


def api_call(
    method,
    path,
    user_id=None,
    body=None,
    raise_errors=True,
):
    async def execute():
        headers = {}

        if user_id is not None:
            token = issue_demo_token(user_id)
            headers["Authorization"] = f"Bearer {token}"

        transport = httpx.ASGITransport(
            app=app,
            raise_app_exceptions=raise_errors,
        )

        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            return await client.request(
                method,
                path,
                headers=headers,
                json=body,
            )

    return asyncio.run(execute())


def submit(body=None, user_id="provider-east"):
    return api_call(
        "POST",
        "/v1/provider/requests",
        user_id,
        body if body is not None else payload(),
    )


def test_successful_submission_and_audit(database):
    response = submit()

    assert response.status_code == 201

    result = response.json()

    assert result["status"] == "pending"
    assert result["outcome"] is None
    assert result["member_id"] == 1
    assert len(result["procedures"]) == 2

    with database() as session:
        request = session.get(
            AuthorizationRequest,
            result["id"],
        )

        assert request.submitted_by == "provider-east"

        event = session.scalar(
            select(AuditEvent).where(
                AuditEvent.request_id == request.id,
                AuditEvent.action == "submitted",
            )
        )

        assert event is not None
        assert event.actor_id == "provider-east"
        assert event.occurred_at is not None
        assert event.details["procedure_count"] == 2
        assert "clinical_note" not in event.details


@pytest.mark.parametrize(
    "user_id,expected",
    [
        (None, 401),
        ("member-001", 403),
        ("reviewer-001", 403),
        ("admin-001", 403),
    ],
)
def test_only_providers_can_submit(
    database,
    user_id,
    expected,
):
    response = submit(user_id=user_id)

    assert response.status_code == expected


def test_patient_not_linked(database):
    response = submit(payload(member_id=2))

    assert response.status_code == 422

    assert response.json()["detail"]["code"] == "PATIENT_NOT_LINKED"


def test_expired_coverage(database):
    response = submit(payload(member_id=3))

    assert response.status_code == 422

    assert response.json()["detail"]["code"] == "COVERAGE_INACTIVE"


@pytest.mark.parametrize(
    "service_date,expected,error_code",
    [
        (
            "2026-12-31",
            422,
            "SERVICE_DATE_IN_PAST",
        ),
        ("2027-01-01", 201, None),
        ("2028-01-01", 201, None),
        (
            "2028-01-02",
            422,
            "SERVICE_DATE_TOO_FAR",
        ),
    ],
)
def test_service_date_boundaries(
    database,
    service_date,
    expected,
    error_code,
):
    response = submit(payload(service_date=service_date))

    assert response.status_code == expected

    if error_code:
        assert response.json()["detail"]["code"] == error_code


@pytest.mark.parametrize(
    "changes",
    [
        {"diagnosis_code": "INVALID"},
        {"procedures": []},
        {"status": "decided"},
        {
            "procedures": [
                {
                    "code_system": "CPT",
                    "procedure_code": "97110",
                    "units": 0,
                }
            ]
        },
        {
            "procedures": [
                {
                    "code_system": "CPT",
                    "procedure_code": "97110",
                    "units": 31,
                }
            ]
        },
        {
            "procedures": [
                {
                    "code_system": "CPT",
                    "procedure_code": "97110",
                    "units": "6",
                }
            ]
        },
        {
            "procedures": [
                {
                    "code_system": "CPT",
                    "procedure_code": "ABCDE",
                    "units": 1,
                }
            ]
        },
        {
            "procedures": [
                {
                    "code_system": "HCPCS",
                    "procedure_code": "97110",
                    "units": 1,
                }
            ]
        },
    ],
)
def test_invalid_submission(database, changes):
    response = submit(payload(**changes))

    assert response.status_code == 422


def test_resource_visibility(database):
    east = submit()

    hawaii = submit(
        payload(member_id=2),
        user_id="provider-hawaii",
    )

    assert east.status_code == 201
    assert hawaii.status_code == 201

    east_id = east.json()["id"]
    hawaii_id = hawaii.json()["id"]

    cases = [
        (
            "provider-east",
            "/v1/provider/requests",
        ),
        (
            "member-001",
            "/v1/member/requests",
        ),
    ]

    for user_id, path in cases:
        listing = api_call(
            "GET",
            path,
            user_id,
        )

        assert listing.status_code == 200

        ids = {item["id"] for item in listing.json()}

        assert east_id in ids
        assert hawaii_id not in ids

        allowed = api_call(
            "GET",
            f"{path}/{east_id}",
            user_id,
        )

        denied = api_call(
            "GET",
            f"{path}/{hawaii_id}",
            user_id,
        )

        assert allowed.status_code == 200
        assert denied.status_code == 404


def test_member_response_hides_internal_data(
    database,
):
    created = submit()

    assert created.status_code == 201

    request_id = created.json()["id"]

    # Simulate a completed review in test data.
    # Isolate member response privacy from reviewer API behavior.
    with database() as session, session.begin():
        request = session.get(
            AuthorizationRequest,
            request_id,
        )

        items = list(
            session.scalars(
                select(AuthorizationProcedure)
                .where(AuthorizationProcedure.request_id == request_id)
                .order_by(AuthorizationProcedure.id)
            ).all()
        )

        items[0].decision = "approved"
        items[1].decision = "denied"
        items[1].decision_reason = "Internal test reason"

        # Persist procedure decisions before finalization.
        session.flush()

        request.status = "decided"
        request.reviewer_id = "reviewer-001"
        request.decided_at = datetime.now(UTC)

    response = api_call(
        "GET",
        f"/v1/member/requests/{request_id}",
        "member-001",
    )

    assert response.status_code == 200

    result = response.json()

    assert result["outcome"] == "partially_approved"
    assert "clinical_note" not in result
    assert "reviewer_id" not in result
    assert "diagnosis_code" not in result

    for procedure in result["procedures"]:
        assert "decision_reason" not in procedure

    assert "Internal test reason" not in response.text
    assert "Synthetic clinical note" not in response.text


def test_audit_failure_rolls_back_submission(
    database,
    monkeypatch,
):
    def row_counts():
        with database() as session:
            return tuple(
                session.scalar(select(func.count()).select_from(model))
                for model in (
                    AuthorizationRequest,
                    AuthorizationProcedure,
                    AuditEvent,
                )
            )

    before = row_counts()

    def invalid_audit_event(**kwargs):
        kwargs["actor_id"] = "nonexistent-user"
        return AuditEvent(**kwargs)

    monkeypatch.setattr(
        provider,
        "AuditEvent",
        invalid_audit_event,
    )

    response = api_call(
        "POST",
        "/v1/provider/requests",
        "provider-east",
        payload(),
        raise_errors=False,
    )

    assert response.status_code == 500
    assert row_counts() == before


def test_timezone_boundary_through_api(
    database,
    monkeypatch,
):
    instant = datetime(2027, 1, 1, 6, 0, tzinfo=UTC)

    monkeypatch.setattr(
        provider,
        "local_today",
        lambda timezone_name: local_today(
            timezone_name,
            instant,
        ),
    )

    east = submit(payload(service_date="2026-12-31"))

    hawaii = submit(
        payload(
            member_id=2,
            service_date="2026-12-31",
        ),
        user_id="provider-hawaii",
    )

    assert east.status_code == 422

    assert east.json()["detail"]["code"] == "SERVICE_DATE_IN_PAST"

    assert hawaii.status_code == 201


def test_validation_does_not_echo_input(database):
    sensitive_value = "synthetic-sensitive-value"

    response = submit(payload(unexpected=sensitive_value))

    assert response.status_code == 422
    assert sensitive_value not in response.text

    for error in response.json()["detail"]:
        assert "input" not in error
        assert "ctx" not in error
