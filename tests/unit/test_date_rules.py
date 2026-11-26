from datetime import UTC, date, datetime

import pytest

from app.date_rules import local_today, one_year_later


def test_same_instant_different_practice_dates():
    instant = datetime(2027, 1, 1, 6, 0, tzinfo=UTC)

    assert local_today(
        "America/New_York",
        instant,
    ) == date(2027, 1, 1)

    assert local_today(
        "Pacific/Honolulu",
        instant,
    ) == date(2026, 12, 31)


def test_leap_year_boundary():
    assert one_year_later(date(2028, 2, 29)) == date(2029, 2, 28)


def test_naive_datetime_rejected():
    with pytest.raises(ValueError):
        local_today(
            "America/New_York",
            datetime(2027, 1, 1),
        )
