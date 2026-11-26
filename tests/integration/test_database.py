from datetime import date

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import (
    Coverage,
    PracticeMember,
    ReviewerPatient,
    User,
)


def test_database_connection() -> None:
    with SessionLocal() as session:
        assert session.execute(text("SELECT 1")).scalar_one() == 1


def test_seeded_provider_identity() -> None:
    with SessionLocal() as session:
        provider = session.get(User, "provider-east")

        assert provider is not None
        assert provider.role == "provider"
        assert provider.practice_id == 1


def test_member_practice_relationship() -> None:
    with SessionLocal() as session:
        assert session.get(PracticeMember, (1, 1)) is not None
        assert session.get(PracticeMember, (1, 2)) is None


def test_reviewer_patient_relationship() -> None:
    with SessionLocal() as session:
        assert session.get(ReviewerPatient, ("reviewer-002", 1)) is not None

        assert session.get(ReviewerPatient, ("reviewer-001", 1)) is None


def test_active_coverage_exists_on_service_date() -> None:
    service_date = date(2027, 1, 1)

    with SessionLocal() as session:
        coverage = session.scalar(
            select(Coverage).where(
                Coverage.member_id == 1,
                Coverage.start_date <= service_date,
                Coverage.end_date >= service_date,
            )
        )

        assert coverage is not None


def test_database_rejects_invalid_coverage_dates() -> None:
    with SessionLocal() as session:
        session.add(
            Coverage(
                member_id=1,
                start_date=date(2027, 12, 31),
                end_date=date(2027, 1, 1),
            )
        )

        with pytest.raises(IntegrityError) as exc:
            session.flush()

        assert exc.value.orig.diag.constraint_name == "ck_coverages_valid_dates"

        session.rollback()


def test_database_rejects_duplicate_practice_member() -> None:
    with SessionLocal() as session:
        session.add(PracticeMember(practice_id=1, member_id=1))

        with pytest.raises(IntegrityError) as exc:
            session.flush()

        assert exc.value.orig.sqlstate == "23505"

        session.rollback()
