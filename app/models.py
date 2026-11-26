from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Member(Base):
    __tablename__ = "members"

    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120))


class Practice(Base):
    __tablename__ = "practices"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    timezone: Mapped[str] = mapped_column(String(64))


class User(Base):
    __tablename__ = "users"

    __table_args__ = (
        CheckConstraint(
            "role IN ('member', 'provider', 'reviewer', 'admin')",
            name="ck_users_valid_role",
        ),
        CheckConstraint(
            """
            (role = 'member'
                AND member_id IS NOT NULL
                AND practice_id IS NULL)
            OR
            (role = 'provider'
                AND practice_id IS NOT NULL
                AND member_id IS NULL)
            OR
            (role IN ('reviewer', 'admin')
                AND member_id IS NULL
                AND practice_id IS NULL)
            """,
            name="ck_users_role_association",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(64),
        primary_key=True,
    )

    display_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20))

    member_id: Mapped[int | None] = mapped_column(
        ForeignKey("members.id"),
        unique=True,
    )

    practice_id: Mapped[int | None] = mapped_column(
        ForeignKey("practices.id"),
        index=True,
    )


class Coverage(Base):
    __tablename__ = "coverages"

    __table_args__ = (
        CheckConstraint(
            "end_date >= start_date",
            name="ck_coverages_valid_dates",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"),
        index=True,
    )

    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)


class PracticeMember(Base):
    __tablename__ = "practice_members"

    practice_id: Mapped[int] = mapped_column(
        ForeignKey("practices.id"),
        primary_key=True,
    )

    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"),
        primary_key=True,
    )


class ReviewerPatient(Base):
    __tablename__ = "reviewer_patients"

    reviewer_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"),
        primary_key=True,
    )

    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"),
        primary_key=True,
    )


class AuthorizationRequest(Base):
    __tablename__ = "authorization_requests"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'in_review', 'decided')",
            name="ck_auth_requests_status",
        ),
        CheckConstraint(
            """
            (status = 'pending'
                AND reviewer_id IS NULL
                AND decided_at IS NULL)
            OR
            (status = 'in_review'
                AND reviewer_id IS NOT NULL
                AND decided_at IS NULL)
            OR
            (status = 'decided'
                AND reviewer_id IS NOT NULL
                AND decided_at IS NOT NULL)
            """,
            name="ck_auth_requests_workflow",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"),
        index=True,
    )

    practice_id: Mapped[int] = mapped_column(
        ForeignKey("practices.id"),
        index=True,
    )

    submitted_by: Mapped[str] = mapped_column(
        ForeignKey("users.id"),
    )

    diagnosis_code: Mapped[str] = mapped_column(
        String(16),
    )

    service_date: Mapped[date] = mapped_column(Date)

    clinical_note: Mapped[str | None] = mapped_column(Text)

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending",
        index=True,
    )

    reviewer_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id"),
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )


class AuthorizationProcedure(Base):
    __tablename__ = "authorization_procedures"

    __table_args__ = (
        CheckConstraint(
            "code_system IN ('CPT', 'HCPCS')",
            name="ck_auth_procedures_code_system",
        ),
        CheckConstraint(
            "units BETWEEN 1 AND 30",
            name="ck_auth_procedures_units",
        ),
        CheckConstraint(
            "decision IN ('pending', 'approved', 'denied')",
            name="ck_auth_procedures_decision",
        ),
        CheckConstraint(
            """
            (decision = 'pending' AND decision_reason IS NULL)
            OR decision = 'approved'
            OR (
                decision = 'denied'
                AND decision_reason IS NOT NULL
                AND length(btrim(decision_reason)) > 0
            )
            """,
            name="ck_auth_procedures_decision_reason",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    request_id: Mapped[int] = mapped_column(
        ForeignKey("authorization_requests.id"),
        index=True,
    )

    code_system: Mapped[str] = mapped_column(String(10))

    procedure_code: Mapped[str] = mapped_column(String(16))

    units: Mapped[int]

    decision: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending",
    )

    decision_reason: Mapped[str | None] = mapped_column(Text)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(primary_key=True)

    request_id: Mapped[int] = mapped_column(
        ForeignKey("authorization_requests.id"),
        index=True,
    )

    actor_id: Mapped[str] = mapped_column(
        ForeignKey("users.id"),
        index=True,
    )

    action: Mapped[str] = mapped_column(String(64))

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    details: Mapped[dict] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
