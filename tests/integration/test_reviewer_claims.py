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


def submit_decisions(
    request_id,
    decisions,
    user_id="reviewer-001",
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
            return await client.post(
                f"/v1/reviewer/requests/{request_id}/decision",
                headers=headers,
                json={"decisions": decisions},
            )

    return asyncio.run(execute())


def get_procedure_ids(request_id):
    with SessionLocal() as session:
        return list(
            session.scalars(
                select(AuthorizationProcedure.id)
                .where(AuthorizationProcedure.request_id == request_id)
                .order_by(AuthorizationProcedure.id)
            ).all()
        )


@pytest.fixture
def claimed_request(create_request):
    request_id = create_request()

    with SessionLocal.begin() as session:
        session.add(
            AuthorizationProcedure(
                request_id=request_id,
                code_system="HCPCS",
                procedure_code="E0114",
                units=1,
            )
        )

    assert claim(request_id).status_code == 200

    return request_id, get_procedure_ids(request_id)


def approved_decisions(procedure_ids):
    return [
        {
            "procedure_id": procedure_id,
            "decision": "approved",
        }
        for procedure_id in procedure_ids
    ]


def test_mixed_decision_and_audit(claimed_request):
    request_id, ids = claimed_request

    response = submit_decisions(
        request_id,
        [
            {
                "procedure_id": ids[0],
                "decision": "approved",
            },
            {
                "procedure_id": ids[1],
                "decision": "denied",
                "reason": "Synthetic denial reason",
            },
        ],
    )

    assert response.status_code == 200

    result = response.json()

    assert result["status"] == "decided"
    assert result["outcome"] == "partially_approved"
    assert result["reviewer_id"] == "reviewer-001"
    assert result["decided_at"] is not None

    assert result["procedures"][0]["decision"] == "approved"
    assert result["procedures"][1]["decision"] == "denied"

    with SessionLocal() as session:
        request = session.get(
            AuthorizationRequest,
            request_id,
        )

        assert request.status == "decided"
        assert request.decided_at is not None

        event = session.scalar(
            select(AuditEvent).where(
                AuditEvent.request_id == request_id,
                AuditEvent.action == "decision_finalized",
            )
        )

        assert event is not None
        assert event.actor_id == "reviewer-001"
        assert event.details["outcome"] == "partially_approved"
        assert len(event.details["decisions"]) == 2

    member_response = api_call(
        "GET",
        f"/v1/member/requests/{request_id}",
        "member-002",
    )

    assert member_response.status_code == 200
    assert member_response.json()["outcome"] == "partially_approved"

    assert "clinical_note" not in member_response.json()
    assert "Synthetic denial reason" not in member_response.text

    for item in member_response.json()["procedures"]:
        assert "decision_reason" not in item


@pytest.mark.parametrize(
    "decision",
    ["approved", "denied"],
)
def test_uniform_decision_outcome(
    claimed_request,
    decision,
):
    request_id, ids = claimed_request

    decisions = [
        {
            "procedure_id": procedure_id,
            "decision": decision,
            "reason": ("Synthetic test reason" if decision == "denied" else None),
        }
        for procedure_id in ids
    ]

    response = submit_decisions(
        request_id,
        decisions,
    )

    assert response.status_code == 200
    assert response.json()["outcome"] == decision


def test_assigned_reviewer_visibility(claimed_request):
    request_id, ids = claimed_request

    listing = api_call(
        "GET",
        "/v1/reviewer/requests",
        "reviewer-001",
    )

    assert listing.status_code == 200
    assert request_id in {item["id"] for item in listing.json()}

    response = api_call(
        "GET",
        f"/v1/reviewer/requests/{request_id}",
        "reviewer-001",
    )

    assert response.status_code == 200
    assert response.json()["clinical_note"] is not None

    assert {item["id"] for item in response.json()["procedures"]} == set(ids)

    denied = api_call(
        "GET",
        f"/v1/reviewer/requests/{request_id}",
        "reviewer-002",
    )

    assert denied.status_code == 404


def test_unassigned_reviewer_cannot_decide(
    claimed_request,
):
    request_id, ids = claimed_request

    response = submit_decisions(
        request_id,
        approved_decisions(ids),
        user_id="reviewer-002",
    )

    assert response.status_code == 404


def test_pending_request_cannot_be_decided(
    create_request,
):
    request_id = create_request()

    response = submit_decisions(
        request_id,
        approved_decisions(get_procedure_ids(request_id)),
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "reason",
    [None, "", " \t "],
)
def test_decision_denial_requires_reason(
    claimed_request,
    reason,
):
    request_id, ids = claimed_request

    decisions = [
        {
            "procedure_id": ids[0],
            "decision": "approved",
        },
        {
            "procedure_id": ids[1],
            "decision": "denied",
            "reason": reason,
        },
    ]

    response = submit_decisions(
        request_id,
        decisions,
    )

    assert response.status_code == 422

    with SessionLocal() as session:
        request = session.get(
            AuthorizationRequest,
            request_id,
        )
        assert request.status == "in_review"


@pytest.mark.parametrize(
    "case",
    ["missing", "foreign", "duplicate"],
)
def test_exact_procedure_decision_set(
    claimed_request,
    create_request,
    case,
):
    request_id, ids = claimed_request

    decisions = approved_decisions(ids)

    if case == "missing":
        decisions.pop()

    elif case == "foreign":
        other_request = create_request()
        other_ids = get_procedure_ids(other_request)

        decisions[1]["procedure_id"] = other_ids[0]

    elif case == "duplicate":
        decisions[1]["procedure_id"] = ids[0]

    response = submit_decisions(
        request_id,
        decisions,
    )

    assert response.status_code == 422

    with SessionLocal() as session:
        request = session.get(
            AuthorizationRequest,
            request_id,
        )

        assert request.status == "in_review"
        assert request.decided_at is None

        for procedure_id in ids:
            procedure = session.get(
                AuthorizationProcedure,
                procedure_id,
            )

            assert procedure.decision == "pending"


def test_final_decision_cannot_be_changed(
    claimed_request,
):
    request_id, ids = claimed_request

    first = submit_decisions(
        request_id,
        approved_decisions(ids),
    )

    assert first.status_code == 200

    second = submit_decisions(
        request_id,
        [
            {
                "procedure_id": item,
                "decision": "denied",
                "reason": "Attempted change",
            }
            for item in ids
        ],
    )

    assert second.status_code == 409

    assert second.json()["detail"]["code"] == "DECISION_ALREADY_FINAL"

    with SessionLocal() as session:
        for procedure_id in ids:
            procedure = session.get(
                AuthorizationProcedure,
                procedure_id,
            )

            assert procedure.decision == "approved"

        events = session.scalars(
            select(AuditEvent).where(
                AuditEvent.request_id == request_id,
                AuditEvent.action == "decision_finalized",
            )
        ).all()

        assert len(events) == 1


def test_concurrent_finalization(claimed_request):
    request_id, ids = claimed_request

    barrier = Barrier(2, timeout=10)

    def compete(decision):
        barrier.wait()

        response = submit_decisions(
            request_id,
            [
                {
                    "procedure_id": item,
                    "decision": decision,
                    "reason": ("Synthetic denial" if decision == "denied" else None),
                }
                for item in ids
            ],
        )

        return decision, response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(
                compete,
                ["approved", "denied"],
            )
        )

    assert sorted(status for _, status in results) == [200, 409]

    winner = next(decision for decision, status in results if status == 200)

    with SessionLocal() as session:
        for procedure_id in ids:
            procedure = session.get(
                AuthorizationProcedure,
                procedure_id,
            )

            assert procedure.decision == winner

        events = session.scalars(
            select(AuditEvent).where(
                AuditEvent.request_id == request_id,
                AuditEvent.action == "decision_finalized",
            )
        ).all()

        assert len(events) == 1


def test_decision_audit_failure_rolls_back(
    claimed_request,
    monkeypatch,
):
    request_id, ids = claimed_request

    def invalid_audit_event(**kwargs):
        kwargs["actor_id"] = "nonexistent-user"
        return AuditEvent(**kwargs)

    monkeypatch.setattr(
        "app.reviewer_decisions.AuditEvent",
        invalid_audit_event,
    )

    response = submit_decisions(
        request_id,
        approved_decisions(ids),
        raise_errors=False,
    )

    assert response.status_code == 500

    with SessionLocal() as session:
        request = session.get(
            AuthorizationRequest,
            request_id,
        )

        assert request.status == "in_review"
        assert request.decided_at is None

        for procedure_id in ids:
            procedure = session.get(
                AuthorizationProcedure,
                procedure_id,
            )

            assert procedure.decision == "pending"

        events = session.scalars(
            select(AuditEvent).where(
                AuditEvent.request_id == request_id,
                AuditEvent.action == "decision_finalized",
            )
        ).all()

        assert len(events) == 0


@pytest.mark.parametrize(
    "user_id,expected",
    [
        (None, 401),
        ("member-002", 403),
        ("provider-hawaii", 403),
        ("admin-001", 403),
    ],
)
def test_only_reviewer_can_finalize(
    claimed_request,
    user_id,
    expected,
):
    request_id, ids = claimed_request

    response = submit_decisions(
        request_id,
        approved_decisions(ids),
        user_id=user_id,
    )

    assert response.status_code == expected


def admin_call(
    method,
    path,
    user_id="admin-001",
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


def reassign(
    request_id,
    reviewer_id="reviewer-002",
    reason="Synthetic workload balancing",
    raise_errors=True,
):
    return admin_call(
        "POST",
        f"/v1/admin/requests/{request_id}/reassign",
        body={
            "reviewer_id": reviewer_id,
            "reason": reason,
        },
        raise_errors=raise_errors,
    )


def test_admin_visibility_and_audit(
    create_request,
    claimed_request,
):
    pending_id = create_request(member_id=1)
    decided_id, ids = claimed_request

    decision = submit_decisions(
        decided_id,
        [
            {
                "procedure_id": ids[0],
                "decision": "approved",
            },
            {
                "procedure_id": ids[1],
                "decision": "denied",
                "reason": "Synthetic internal denial",
            },
        ],
    )

    assert decision.status_code == 200

    response = admin_call(
        "GET",
        "/v1/admin/requests?limit=100",
    )

    assert response.status_code == 200

    visible_ids = {item["id"] for item in response.json()}

    assert pending_id in visible_ids
    assert decided_id in visible_ids

    pending = admin_call(
        "GET",
        f"/v1/admin/requests/{pending_id}",
    )

    assert pending.status_code == 200
    assert pending.json()["reviewer_id"] is None

    detail = admin_call(
        "GET",
        f"/v1/admin/requests/{decided_id}",
    )

    assert detail.status_code == 200

    result = detail.json()

    assert result["status"] == "decided"
    assert result["outcome"] == "partially_approved"
    assert result["clinical_note"] is not None
    assert result["submitted_by"] == "provider-hawaii"
    assert result["reviewer_id"] == "reviewer-001"

    assert result["procedures"][1]["decision_reason"] == ("Synthetic internal denial")

    history = admin_call(
        "GET",
        f"/v1/admin/requests/{decided_id}/audit",
    )

    assert history.status_code == 200

    events = history.json()

    assert [item["action"] for item in events] == [
        "submitted",
        "claimed",
        "decision_finalized",
    ]

    assert [item["actor_id"] for item in events] == [
        "provider-hawaii",
        "reviewer-001",
        "reviewer-001",
    ]


def test_reviewer_workload_changes(
    create_request,
):
    request_id = create_request()

    def counts():
        response = admin_call(
            "GET",
            "/v1/admin/reviewer-workload",
        )

        assert response.status_code == 200

        return {item["reviewer_id"]: item["open_requests"] for item in response.json()}

    before = counts()

    assert claim(request_id).status_code == 200

    claimed = counts()

    assert claimed["reviewer-001"] == (before["reviewer-001"] + 1)

    assert reassign(request_id).status_code == 200

    reassigned = counts()

    assert reassigned["reviewer-001"] == (before["reviewer-001"])

    assert reassigned["reviewer-002"] == (before["reviewer-002"] + 1)

    response = submit_decisions(
        request_id,
        approved_decisions(get_procedure_ids(request_id)),
        user_id="reviewer-002",
    )

    assert response.status_code == 200

    assert counts() == before


@pytest.mark.parametrize(
    "user_id,expected",
    [
        (None, 401),
        ("member-001", 403),
        ("provider-east", 403),
        ("reviewer-001", 403),
    ],
)
@pytest.mark.parametrize(
    "operation",
    [
        "list",
        "detail",
        "audit",
        "reassign",
        "workload",
    ],
)
def test_admin_endpoints_require_admin_role(
    claimed_request,
    user_id,
    expected,
    operation,
):
    request_id, _ = claimed_request

    base = f"/v1/admin/requests/{request_id}"

    paths = {
        "list": "/v1/admin/requests",
        "detail": base,
        "audit": f"{base}/audit",
        "reassign": f"{base}/reassign",
        "workload": "/v1/admin/reviewer-workload",
    }

    response = admin_call(
        "POST" if operation == "reassign" else "GET",
        paths[operation],
        user_id=user_id,
        body={
            "reviewer_id": "reviewer-002",
            "reason": "Synthetic reassignment",
        }
        if operation == "reassign"
        else None,
    )

    assert response.status_code == expected


def test_admin_reassignment_and_ownership(
    claimed_request,
):
    request_id, ids = claimed_request

    response = reassign(request_id)

    assert response.status_code == 200

    assert response.json() == {
        "id": request_id,
        "status": "in_review",
        "previous_reviewer_id": "reviewer-001",
        "reviewer_id": "reviewer-002",
    }

    old_view = api_call(
        "GET",
        f"/v1/reviewer/requests/{request_id}",
        "reviewer-001",
    )

    assert old_view.status_code == 404

    old_decision = submit_decisions(
        request_id,
        approved_decisions(ids),
        user_id="reviewer-001",
    )

    assert old_decision.status_code == 404

    new_view = api_call(
        "GET",
        f"/v1/reviewer/requests/{request_id}",
        "reviewer-002",
    )

    assert new_view.status_code == 200
    assert new_view.json()["reviewer_id"] == "reviewer-002"

    with SessionLocal() as session:
        event = session.scalar(
            select(AuditEvent).where(
                AuditEvent.request_id == request_id,
                AuditEvent.action == "reassigned",
            )
        )

        assert event is not None
        assert event.actor_id == "admin-001"

        assert event.details["previous_reviewer_id"] == ("reviewer-001")

        assert event.details["new_reviewer_id"] == ("reviewer-002")

        assert event.details["reason"] == ("Synthetic workload balancing")

    new_decision = submit_decisions(
        request_id,
        approved_decisions(ids),
        user_id="reviewer-002",
    )

    assert new_decision.status_code == 200


@pytest.mark.parametrize(
    "target",
    ["unknown-user", "member-001"],
)
def test_invalid_reassignment_target(
    claimed_request,
    target,
):
    request_id, _ = claimed_request

    response = reassign(
        request_id,
        reviewer_id=target,
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == ("INVALID_REVIEWER")


def test_same_reviewer_reassignment_rejected(
    claimed_request,
):
    request_id, _ = claimed_request

    response = reassign(
        request_id,
        reviewer_id="reviewer-001",
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == ("REVIEWER_ALREADY_ASSIGNED")


def test_reassignment_conflict_of_interest(
    create_request,
):
    request_id = create_request(member_id=1)

    assert claim(request_id).status_code == 200

    response = reassign(
        request_id,
        reviewer_id="reviewer-002",
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == ("REVIEWER_CONFLICT_OF_INTEREST")

    with SessionLocal() as session:
        request = session.get(
            AuthorizationRequest,
            request_id,
        )

        assert request.reviewer_id == "reviewer-001"


def test_pending_request_cannot_be_reassigned(
    create_request,
):
    request_id = create_request()

    response = reassign(request_id)

    assert response.status_code == 409


def test_decided_request_cannot_be_reassigned(
    claimed_request,
):
    request_id, ids = claimed_request

    response = submit_decisions(
        request_id,
        approved_decisions(ids),
    )

    assert response.status_code == 200

    denied = reassign(request_id)

    assert denied.status_code == 409

    with SessionLocal() as session:
        request = session.get(
            AuthorizationRequest,
            request_id,
        )

        assert request.status == "decided"
        assert request.reviewer_id == "reviewer-001"


def test_unknown_request_reassignment(
    create_request,
):
    assert reassign(-1).status_code == 404


def test_reassignment_audit_failure_rolls_back(
    claimed_request,
    monkeypatch,
):
    request_id, _ = claimed_request

    def invalid_audit_event(**kwargs):
        kwargs["actor_id"] = "nonexistent-user"
        return AuditEvent(**kwargs)

    monkeypatch.setattr(
        "app.admin.AuditEvent",
        invalid_audit_event,
    )

    response = reassign(
        request_id,
        raise_errors=False,
    )

    assert response.status_code == 500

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
                AuditEvent.action == "reassigned",
            )
        ).all()

        assert len(events) == 0


def test_concurrent_reassignment_and_finalization(
    claimed_request,
):
    request_id, ids = claimed_request

    barrier = Barrier(2, timeout=10)

    def finalize():
        barrier.wait()

        return submit_decisions(
            request_id,
            approved_decisions(ids),
        )

    def transfer():
        barrier.wait()

        return reassign(request_id)

    with ThreadPoolExecutor(max_workers=2) as executor:
        decision_future = executor.submit(finalize)
        transfer_future = executor.submit(transfer)

        decision = decision_future.result(timeout=20)
        reassignment = transfer_future.result(timeout=20)

    statuses = (
        decision.status_code,
        reassignment.status_code,
    )

    assert statuses in {
        (200, 409),
        (404, 200),
    }

    with SessionLocal() as session:
        request = session.get(
            AuthorizationRequest,
            request_id,
        )

        actions = session.scalars(
            select(AuditEvent.action)
            .where(AuditEvent.request_id == request_id)
            .order_by(AuditEvent.id)
        ).all()

        if decision.status_code == 200:
            assert request.status == "decided"
            assert request.reviewer_id == "reviewer-001"

            assert actions.count("decision_finalized") == 1
            assert "reassigned" not in actions

        else:
            assert request.status == "in_review"
            assert request.reviewer_id == "reviewer-002"

            assert actions.count("reassigned") == 1
            assert "decision_finalized" not in actions

            for procedure_id in ids:
                procedure = session.get(
                    AuthorizationProcedure,
                    procedure_id,
                )

                assert procedure.decision == "pending"


@pytest.mark.parametrize(
    "reason",
    [None, " \t "],
)
def test_reassignment_requires_reason(
    claimed_request,
    reason,
):
    request_id, _ = claimed_request

    response = reassign(
        request_id,
        reason=reason,
    )

    assert response.status_code == 422


def test_unknown_admin_request_details(
    create_request,
):
    for path in (
        "/v1/admin/requests/-1",
        "/v1/admin/requests/-1/audit",
    ):
        assert (
            admin_call(
                "GET",
                path,
            ).status_code
            == 404
        )
