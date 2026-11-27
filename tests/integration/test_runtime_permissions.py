import asyncio
import secrets
from datetime import date
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from app import (
    admin,
    member,
    provider,
    reviewer,
    reviewer_decisions,
    security,
)
from app.database import engine
from app.main import app
from app.security import issue_demo_token

GRANTS_FILE = (
    Path(__file__).resolve().parents[2] / "deploy" / "postgres" / "runtime_grants.sql"
)


@pytest.fixture
def restricted_database(monkeypatch):
    monkeypatch.setenv(
        "JWT_SECRET",
        secrets.token_hex(32),
    )

    role = f"prior_auth_runtime_{uuid4().hex}"

    with engine.connect() as connection:
        transaction = connection.begin()

        try:
            quoted_role = connection.dialect.identifier_preparer.quote_identifier(role)

            connection.exec_driver_sql(f"CREATE ROLE {quoted_role} NOLOGIN")

            grants = GRANTS_FILE.read_text().replace(
                "prior_auth_runtime",
                quoted_role,
            )

            for statement in grants.split(";"):
                if statement.strip():
                    connection.exec_driver_sql(statement)

            connection.exec_driver_sql(f"SET LOCAL ROLE {quoted_role}")

            assert (
                connection.exec_driver_sql("SELECT current_user").scalar_one() == role
            )

            factory = sessionmaker(
                bind=connection,
                expire_on_commit=False,
                autoflush=False,
                join_transaction_mode="create_savepoint",
            )

            for module in (
                admin,
                member,
                provider,
                reviewer,
                reviewer_decisions,
                security,
            ):
                monkeypatch.setattr(
                    module,
                    "SessionLocal",
                    factory,
                )

            monkeypatch.setattr(
                provider,
                "local_today",
                lambda timezone_name: date(2027, 1, 1),
            )

            yield connection

        finally:
            transaction.rollback()


def headers(user_id):
    return {"Authorization": (f"Bearer {issue_demo_token(user_id)}")}


def test_complete_workflow_with_restricted_role(
    restricted_database,
):
    async def execute():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            submitted = await client.post(
                "/v1/provider/requests",
                headers=headers("provider-hawaii"),
                json={
                    "member_id": 2,
                    "diagnosis_code": "M25.561",
                    "service_date": "2027-01-10",
                    "clinical_note": "Synthetic permission test",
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
                },
            )

            assert submitted.status_code == 201, submitted.text

            request = submitted.json()
            request_id = request["id"]
            procedures = request["procedures"]

            claimed = await client.post(
                f"/v1/reviewer/requests/{request_id}/claim",
                headers=headers("reviewer-001"),
            )

            assert claimed.status_code == 200, claimed.text

            reassigned = await client.post(
                f"/v1/admin/requests/{request_id}/reassign",
                headers=headers("admin-001"),
                json={
                    "reviewer_id": "reviewer-002",
                    "reason": "Synthetic reassignment test",
                },
            )

            assert reassigned.status_code == 200, reassigned.text

            finalized = await client.post(
                f"/v1/reviewer/requests/{request_id}/decision",
                headers=headers("reviewer-002"),
                json={
                    "decisions": [
                        {
                            "procedure_id": procedures[0]["id"],
                            "decision": "approved",
                        },
                        {
                            "procedure_id": procedures[1]["id"],
                            "decision": "denied",
                            "reason": "Synthetic denial reason",
                        },
                    ]
                },
            )

            assert finalized.status_code == 200, finalized.text
            assert finalized.json()["status"] == "decided"
            assert finalized.json()["outcome"] == "partially_approved"

            visible = await client.get(
                f"/v1/member/requests/{request_id}",
                headers=headers("member-002"),
            )

            assert visible.status_code == 200
            assert visible.json()["outcome"] == "partially_approved"
            assert "clinical_note" not in visible.json()
            assert "Synthetic denial reason" not in visible.text

            audit = await client.get(
                f"/v1/admin/requests/{request_id}/audit",
                headers=headers("admin-001"),
            )

            assert audit.status_code == 200

            assert [event["action"] for event in audit.json()] == [
                "submitted",
                "claimed",
                "reassigned",
                "decision_finalized",
            ]

    asyncio.run(execute())


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_events SET action = 'modified'",
        "DELETE FROM audit_events",
        "TRUNCATE audit_events",
        "UPDATE users SET role = 'admin'",
        "UPDATE authorization_requests SET member_id = 1",
        "UPDATE authorization_procedures SET units = 1",
        "DELETE FROM authorization_requests",
        "UPDATE alembic_version SET version_num = 'invalid'",
        "ALTER TABLE audit_events DISABLE TRIGGER USER",
        "CREATE TABLE public.unauthorized_table (id integer)",
    ],
    ids=[
        "audit-update",
        "audit-delete",
        "audit-truncate",
        "identity-modification",
        "patient-reassignment",
        "procedure-unit-modification",
        "authorization-delete",
        "migration-modification",
        "disable-audit-triggers",
        "schema-modification",
    ],
)
def test_prohibited_runtime_operations(
    restricted_database,
    statement,
):
    with pytest.raises(DBAPIError) as caught, restricted_database.begin_nested():
        restricted_database.exec_driver_sql(statement)

    assert caught.value.orig.sqlstate == "42501"
