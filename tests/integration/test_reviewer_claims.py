import asyncio
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from threading import Barrier

import httpx
import pytest
from sqlalchemy import delete, select

from app import reviewer
from app.database import SessionLocal
from app.main import app
from app.models import (
    AuditEvent,
    AuthorizationProcedure,
    AuthorizationRequest,
)
from app.security import issue_demo_token


@pytest.fixture
def create_request(monkeypatch):
    monkeypatch.setenv(
        "JWT_SECRET",
        secrets.token_hex(32),
    )

    created_ids = []

    def create(member_id=2):
        practice_id = 1 if member_id == 1 else 2

        submitted_by = "provider-east" if member_id == 1 else "provider-hawaii"

        with SessionLocal.begin() as session:
            request = AuthorizationRequest(
                member_id=member_id,
                practice_id=practice_id,
                submitted_by=submitted_by,
                diagnosis_code="M25.561",
                service_date=date(2027, 1, 10),
                clinical_note="Synthetic reviewer test",
                status="pending",
                created_at=datetime(2000, 1, 1, tzinfo=UTC),
            )

            session.add(request)
            session.flush()

            session.add(
                AuthorizationProcedure(
                    request_id=request.id,
                    code_system="CPT",
                    procedure_code="97110",
                    units=6,
                )
            )

            session.add(
                AuditEvent(
                    request_id=request.id,
                    actor_id=submitted_by,
                    action="submitted",
                )
            )

            request_id = request.id

        created_ids.append(request_id)

        return request_id

    try:
        yield create

    finally:
        if created_ids:
            with SessionLocal.begin() as session:
                for model in (
                    AuditEvent,
                    AuthorizationProcedure,
                ):
                    session.execute(
                        delete(model).where(model.request_id.in_(created_ids))
                    )

                session.execute(
                    delete(AuthorizationRequest).where(
                        AuthorizationRequest.id.in_(created_ids)
                    )
                )


def api_call(
    method,
    path,
    user_id=None,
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
            )

    return asyncio.run(execute())


def claim(
    request_id,
    user_id="reviewer-001",
    raise_errors=True,
):
    return api_call(
        "POST",
        f"/v1/reviewer/requests/{request_id}/claim",
        user_id,
        raise_errors=raise_errors,
    )


def test_queue_excludes_conflicts_and_claimed_requests(
    create_request,
):
    conflicting_id = create_request(member_id=1)
    available_id = create_request(member_id=2)

    response = api_call(
        "GET",
        "/v1/reviewer/queue?limit=100",
        "reviewer-002",
    )

    assert response.status_code == 200

    ids = {item["id"] for item in response.json()}

    assert available_id in ids
    assert conflicting_id not in ids

    assert claim(available_id).status_code == 200

    response = api_call(
        "GET",
        "/v1/reviewer/queue?limit=100",
        "reviewer-002",
    )

    ids = {item["id"] for item in response.json()}

    assert available_id not in ids


def test_successful_claim_and_audit(
    create_request,
):
    request_id = create_request()

    response = claim(request_id)

    assert response.status_code == 200

    assert response.json() == {
        "id": request_id,
        "status": "in_review",
        "reviewer_id": "reviewer-001",
    }

    with SessionLocal() as session:
        request = session.get(
            AuthorizationRequest,
            request_id,
        )

        assert request.status == "in_review"
        assert request.reviewer_id == "reviewer-001"

        events = session.scalars(
            select(AuditEvent).where(
                AuditEvent.request_id == request_id,
                AuditEvent.action == "claimed",
            )
        ).all()

        assert len(events) == 1
        assert events[0].actor_id == "reviewer-001"
        assert events[0].occurred_at is not None


def test_conflict_of_interest(create_request):
    request_id = create_request(member_id=1)

    response = claim(
        request_id,
        "reviewer-002",
    )

    assert response.status_code == 403

    assert response.json()["detail"]["code"] == "REVIEWER_CONFLICT_OF_INTEREST"

    with SessionLocal() as session:
        request = session.get(
            AuthorizationRequest,
            request_id,
        )

        assert request.status == "pending"
        assert request.reviewer_id is None


def test_already_claimed_request(create_request):
    request_id = create_request()

    assert claim(request_id).status_code == 200

    response = claim(
        request_id,
        "reviewer-002",
    )

    assert response.status_code == 409

    assert response.json()["detail"]["code"] == "REQUEST_NOT_AVAILABLE"


def test_unknown_request(create_request):
    response = claim(-1)

    assert response.status_code == 404


@pytest.mark.parametrize(
    "user_id,expected",
    [
        (None, 401),
        ("member-001", 403),
        ("provider-east", 403),
        ("admin-001", 403),
    ],
)
@pytest.mark.parametrize(
    "operation",
    ["queue", "claim"],
)
def test_only_reviewers_allowed(
    create_request,
    user_id,
    expected,
    operation,
):
    if operation == "queue":
        response = api_call(
            "GET",
            "/v1/reviewer/queue",
            user_id,
        )
    else:
        request_id = create_request()

        response = claim(request_id, user_id)

    assert response.status_code == expected


def test_two_reviewers_claim_concurrently(
    create_request,
):
    # Both reviewers are eligible for member 2.
    request_id = create_request(member_id=2)

    barrier = Barrier(2, timeout=10)

    def compete(user_id):
        barrier.wait()

        response = claim(
            request_id,
            user_id,
        )

        return user_id, response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(
                compete,
                [
                    "reviewer-001",
                    "reviewer-002",
                ],
            )
        )

    statuses = sorted(status for _, status in results)

    assert statuses == [200, 409]

    winner = next(user_id for user_id, status in results if status == 200)

    with SessionLocal() as session:
        request = session.get(
            AuthorizationRequest,
            request_id,
        )

        assert request.status == "in_review"
        assert request.reviewer_id == winner

        events = session.scalars(
            select(AuditEvent).where(
                AuditEvent.request_id == request_id,
                AuditEvent.action == "claimed",
            )
        ).all()

        assert len(events) == 1
        assert events[0].actor_id == winner


def test_audit_failure_rolls_back_claim(
    create_request,
    monkeypatch,
):
    request_id = create_request()

    def invalid_audit_event(**kwargs):
        kwargs["actor_id"] = "nonexistent-user"
        return AuditEvent(**kwargs)

    monkeypatch.setattr(
        reviewer,
        "AuditEvent",
        invalid_audit_event,
    )

    response = claim(
        request_id,
        raise_errors=False,
    )

    assert response.status_code == 500

    with SessionLocal() as session:
        request = session.get(
            AuthorizationRequest,
            request_id,
        )

        assert request.status == "pending"
        assert request.reviewer_id is None

        events = session.scalars(
            select(AuditEvent).where(
                AuditEvent.request_id == request_id,
                AuditEvent.action == "claimed",
            )
        ).all()

        assert len(events) == 0
