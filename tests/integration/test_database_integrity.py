from datetime import UTC, date, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import (
    AuditEvent,
    AuthorizationProcedure,
    AuthorizationRequest,
)


@pytest.fixture
def protected_records():
    with SessionLocal() as session:
        request = AuthorizationRequest(
            member_id=2,
            practice_id=2,
            submitted_by="provider-hawaii",
            diagnosis_code="M25.561",
            service_date=date(2027, 1, 10),
            clinical_note="Synthetic finalized request",
            status="in_review",
            reviewer_id="reviewer-001",
        )

        pending = AuthorizationRequest(
            member_id=2,
            practice_id=2,
            submitted_by="provider-hawaii",
            diagnosis_code="M25.561",
            service_date=date(2027, 1, 10),
            status="pending",
        )

        session.add_all([request, pending])
        session.flush()

        procedure = AuthorizationProcedure(
            request_id=request.id,
            code_system="CPT",
            procedure_code="97110",
            units=6,
        )

        session.add(procedure)
        session.flush()

        procedure.decision = "approved"

        session.flush()

        request.status = "decided"
        request.decided_at = datetime.now(UTC)

        event = AuditEvent(
            request_id=request.id,
            actor_id="reviewer-001",
            action="decision_finalized",
            details={"outcome": "approved"},
        )

        session.add(event)
        session.flush()

        yield (
            session,
            {
                "request_id": request.id,
                "procedure_id": procedure.id,
                "audit_id": event.id,
                "pending_id": pending.id,
            },
        )


@pytest.mark.parametrize(
    "statement",
    [
        """
        UPDATE audit_events
        SET action = 'modified'
        WHERE id = :audit_id
        """,
        """
        DELETE FROM audit_events
        WHERE id = :audit_id
        """,
        """
        TRUNCATE audit_events
        """,
        """
        UPDATE authorization_requests
        SET clinical_note = 'Changed after decision'
        WHERE id = :request_id
        """,
        """
        DELETE FROM authorization_requests
        WHERE id = :request_id
        """,
        """
        TRUNCATE authorization_requests CASCADE
        """,
        """
        UPDATE authorization_procedures
        SET decision = 'denied',
            decision_reason = 'Attempted modification'
        WHERE id = :procedure_id
        """,
        """
        DELETE FROM authorization_procedures
        WHERE id = :procedure_id
        """,
        """
        INSERT INTO authorization_procedures
            (request_id, code_system, procedure_code,
             units, decision)
        VALUES
            (:request_id, 'CPT', '97110', 1, 'pending')
        """,
        """
        UPDATE authorization_procedures
        SET request_id = :pending_id
        WHERE id = :procedure_id
        """,
        """
        TRUNCATE authorization_procedures
        """,
    ],
    ids=[
        "audit-update",
        "audit-delete",
        "audit-truncate",
        "final-request-update",
        "final-request-delete",
        "request-truncate",
        "final-procedure-update",
        "final-procedure-delete",
        "final-procedure-insert",
        "procedure-reassignment",
        "procedure-truncate",
    ],
)
def test_protected_database_operations(
    protected_records,
    statement,
):
    session, identifiers = protected_records

    with pytest.raises(IntegrityError) as caught, session.begin_nested():
        session.execute(
            text(statement),
            identifiers,
        )

    assert caught.value.orig.sqlstate == "23514"

    session.expire_all()

    request = session.get(
        AuthorizationRequest,
        identifiers["request_id"],
    )

    procedure = session.get(
        AuthorizationProcedure,
        identifiers["procedure_id"],
    )

    assert request.status == "decided"
    assert procedure.decision == "approved"
    assert procedure.decision_reason is None

    assert request.clinical_note == ("Synthetic finalized request")

    assert procedure.request_id == (identifiers["request_id"])

    event = session.get(
        AuditEvent,
        identifiers["audit_id"],
    )

    assert event is not None
    assert event.action == "decision_finalized"


def test_legitimate_operations_still_allowed(
    protected_records,
):
    session, identifiers = protected_records

    pending = session.get(
        AuthorizationRequest,
        identifiers["pending_id"],
    )

    pending.clinical_note = "Allowed change before finalization"

    session.add(
        AuditEvent(
            request_id=pending.id,
            actor_id="provider-hawaii",
            action="submitted",
        )
    )

    session.flush()

    note = session.scalar(
        text("""
            SELECT clinical_note
            FROM authorization_requests
            WHERE id = :pending_id
        """),
        identifiers,
    )

    assert note == ("Allowed change before finalization")

    count = session.scalar(
        text("""
            SELECT COUNT(*)
            FROM audit_events
            WHERE request_id = :pending_id
        """),
        identifiers,
    )

    assert count == 1
