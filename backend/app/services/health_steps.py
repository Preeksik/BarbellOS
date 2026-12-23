"""Kroki na dzień z próbek Apple Zdrowie w bazie (`core/health_daily.py`)."""

import datetime as dt
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.health_daily import daily_steps
from app.db.models import HealthSample


def load_daily_steps(
    db: Session, user_id: int, start: dt.date, end: dt.date, zone: ZoneInfo
) -> dict[dt.date, int]:
    """Kroki od `start` do `end` włącznie, dni w strefie użytkownika."""
    first = dt.datetime.combine(start, dt.time(), zone)
    last = dt.datetime.combine(end + dt.timedelta(days=1), dt.time(), zone)
    rows = db.execute(
        select(HealthSample.starts_at, HealthSample.source, HealthSample.value).where(
            HealthSample.user_id == user_id,
            HealthSample.type == "steps",
            HealthSample.starts_at >= first,
            HealthSample.starts_at < last,
            HealthSample.value.is_not(None),
        )
    ).all()
    return daily_steps(((at, source, value) for at, source, value in rows), zone)
