from datetime import date

from app.database import SessionLocal
from app.models import (
    Coverage,
    Member,
    Practice,
    PracticeMember,
    ReviewerPatient,
    User,
)


def seed() -> None:
    with SessionLocal() as session, session.begin():
        records = [
            Member(id=1, display_name="Synthetic Member One"),
            Member(id=2, display_name="Synthetic Member Two"),
            Member(id=3, display_name="Synthetic Member Three"),
            Practice(
                id=1,
                name="Synthetic East Practice",
                timezone="America/New_York",
            ),
            Practice(
                id=2,
                name="Synthetic Hawaii Practice",
                timezone="Pacific/Honolulu",
            ),
        ]

        for record in records:
            session.merge(record)

        session.flush()

        users = [
            User(
                id="member-001",
                display_name="Member One",
                role="member",
                member_id=1,
            ),
            User(
                id="member-002",
                display_name="Member Two",
                role="member",
                member_id=2,
            ),
            User(
                id="member-003",
                display_name="Member Three",
                role="member",
                member_id=3,
            ),
            User(
                id="provider-east",
                display_name="East Provider",
                role="provider",
                practice_id=1,
            ),
            User(
                id="provider-hawaii",
                display_name="Hawaii Provider",
                role="provider",
                practice_id=2,
            ),
            User(
                id="reviewer-001",
                display_name="Reviewer One",
                role="reviewer",
            ),
            User(
                id="reviewer-002",
                display_name="Reviewer Two",
                role="reviewer",
            ),
            User(
                id="admin-001",
                display_name="Operations Admin",
                role="admin",
            ),
        ]

        for user in users:
            session.merge(user)

        session.flush()

        records = [
            Coverage(
                id=1,
                member_id=1,
                start_date=date(2025, 1, 1),
                end_date=date(2028, 12, 31),
            ),
            Coverage(
                id=2,
                member_id=2,
                start_date=date(2025, 1, 1),
                end_date=date(2028, 12, 31),
            ),
            Coverage(
                id=3,
                member_id=3,
                start_date=date(2024, 1, 1),
                end_date=date(2024, 12, 31),
            ),
            PracticeMember(practice_id=1, member_id=1),
            PracticeMember(practice_id=1, member_id=3),
            PracticeMember(practice_id=2, member_id=2),
            ReviewerPatient(
                reviewer_id="reviewer-002",
                member_id=1,
            ),
        ]

        for record in records:
            session.merge(record)

    print("Synthetic reference data seeded successfully.")


if __name__ == "__main__":
    seed()
