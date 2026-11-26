from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo


def local_today(
    timezone_name: str,
    now: datetime | None = None,
) -> date:
    instant = now or datetime.now(UTC)

    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("An aware datetime is required")

    return instant.astimezone(ZoneInfo(timezone_name)).date()


def one_year_later(value: date) -> date:
    try:
        return value.replace(year=value.year + 1)
    except ValueError:
        return value.replace(
            year=value.year + 1,
            month=2,
            day=28,
        )
