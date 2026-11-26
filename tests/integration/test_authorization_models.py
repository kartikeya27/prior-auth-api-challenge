from datetime import UTC, date, datetime

import pytest
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import (
    AuditEvent,
    AuthorizationProcedure,
    AuthorizationRequest,
)


def make_request(**overrides):
    values = {
        "member_id": 1,
        "practice_id": 1,
        "submitted_by": "provider-east",
        "diagnosis_code": "M25.561",
        "service_date": date(2027, 1, 1),
        "status": "pending",
    }
    values.update(overrides)
    return AuthorizationRequest(**values)


def test_multiple_procedures():
    with SessionLocal() as session:
        request = make_request()
        session.add(request)
        session.flush()

        procedures = [
            AuthorizationProcedure(
                request_id=request.id,
                code_system="CPT",
                procedure_code="97110",
                units=6,
            ),
            AuthorizationProcedure(
                request_id=request.id,
                code_system="HCPCS",
                procedure_code="E0114",
                units=1,
            ),
        ]

        session.add_all(procedures)
        session.flush()

        assert request.status == "pending"
        assert request.reviewer_id is None
        assert all(p.id is not None for p in procedures)
        assert all(p.decision == "pending" for p in procedures)

        session.rollback()


@pytest.mark.parametrize("units", [0, -1, 31])
def test_invalid_units(units):
    with SessionLocal() as session:
        request = make_request()
        session.add(request)
        session.flush()

        session.add(
            AuthorizationProcedure(
                request_id=request.id,
                code_system="CPT",
                procedure_code="97110",
                units=units,
            )
        )

        with pytest.raises(IntegrityError) as exc:
            session.flush()

        assert exc.value.orig.diag.constraint_name == "ck_auth_procedures_units"

        session.rollback()


@pytest.mark.parametrize("units", [1, 30])
def test_valid_units(units):
    with SessionLocal() as session:
        request = make_request()
        session.add(request)
        session.flush()

        procedure = AuthorizationProcedure(
            request_id=request.id,
            code_system="CPT",
            procedure_code="97110",
            units=units,
        )

        session.add(procedure)
        session.flush()

        assert procedure.units == units

        session.rollback()


@pytest.mark.parametrize("reason", [None, "", "   "])
def test_denial_requires_reason(reason):
    with SessionLocal() as session:
        request = make_request(
            status="in_review",
            reviewer_id="reviewer-001",
        )

        session.add(request)
        session.flush()

        session.add(
            AuthorizationProcedure(
                request_id=request.id,
                code_system="CPT",
                procedure_code="97110",
                units=2,
                decision="denied",
                decision_reason=reason,
            )
        )

        with pytest.raises(IntegrityError) as exc:
            session.flush()

        assert (
            exc.value.orig.diag.constraint_name == "ck_auth_procedures_decision_reason"
        )

        session.rollback()


@pytest.mark.parametrize(
    "status,reviewer_id,decided_at",
    [
        ("pending", "reviewer-001", None),
        ("in_review", None, None),
        ("decided", None, None),
        ("decided", "reviewer-001", None),
        (
            "decided",
            None,
            datetime(2026, 11, 25, tzinfo=UTC),
        ),
    ],
)
def test_invalid_workflow(
    status,
    reviewer_id,
    decided_at,
):
    with SessionLocal() as session:
        session.add(
            make_request(
                status=status,
                reviewer_id=reviewer_id,
                decided_at=decided_at,
            )
        )

        with pytest.raises(IntegrityError) as exc:
            session.flush()

        assert exc.value.orig.diag.constraint_name == "ck_auth_requests_workflow"

        session.rollback()


def test_invalid_code_system():
    with SessionLocal() as session:
        request = make_request()
        session.add(request)
        session.flush()

        session.add(
            AuthorizationProcedure(
                request_id=request.id,
                code_system="INVALID",
                procedure_code="12345",
                units=1,
            )
        )

        with pytest.raises(IntegrityError) as exc:
            session.flush()

        assert exc.value.orig.diag.constraint_name == "ck_auth_procedures_code_system"

        session.rollback()


def test_audit_requires_valid_actor():
    with SessionLocal() as session:
        request = make_request()
        session.add(request)
        session.flush()

        session.add(
            AuditEvent(
                request_id=request.id,
                actor_id="unknown-user",
                action="submitted",
            )
        )

        with pytest.raises(IntegrityError) as exc:
            session.flush()

        assert exc.value.orig.sqlstate == "23503"

        session.rollback()


def test_transaction_rollback():
    with SessionLocal() as session:
        request = make_request()
        session.add(request)
        session.flush()

        request_id = request.id

        procedure = AuthorizationProcedure(
            request_id=request_id,
            code_system="CPT",
            procedure_code="97110",
            units=2,
        )

        event = AuditEvent(
            request_id=request_id,
            actor_id="provider-east",
            action="submitted",
            details={"status": "pending"},
        )

        session.add_all([procedure, event])
        session.flush()

        procedure_id = procedure.id
        event_id = event.id

        session.rollback()

    with SessionLocal() as session:
        assert session.get(AuthorizationRequest, request_id) is None

        assert session.get(AuthorizationProcedure, procedure_id) is None

        assert session.get(AuditEvent, event_id) is None
