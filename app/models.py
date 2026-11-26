from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    String,
)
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
