"""Sen, HRV i tętno spoczynkowe na noc z próbek w bazie (`core/recovery.py`)."""

import datetime as dt
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.recovery import NIGHT_SHIFT, nightly_mean, nightly_sleep
from app.db.models import HealthSample

Nights = dict[dt.date, float]


def load_nights(
    db: Session, user_id: int, start: dt.date, end: dt.date, zone: ZoneInfo
) -> tuple[Nights, Nights, Nights]:
    """Sen (minuty), HRV i tętno spoczynkowe dla nocy od `start` do `end` włącznie."""
    # Noc `start` zaczyna się o 18:00 dnia wcześniej.
    first = dt.datetime.combine(start, dt.time(), zone) - NIGHT_SHIFT
    last = dt.datetime.combine(end + dt.timedelta(days=1), dt.time(), zone) - NIGHT_SHIFT
    rows = db.execute(
        select(
            HealthSample.type,
            HealthSample.starts_at,
            HealthSample.ends_at,
            HealthSample.source,
            HealthSample.label,
            HealthSample.value,
        ).where(
            HealthSample.user_id == user_id,
            HealthSample.type.in_(("sleep", "hrv", "resting_hr")),
            HealthSample.starts_at >= first,
            HealthSample.starts_at < last,
        )
    ).all()
    sleep = nightly_sleep(
        ((r.starts_at, r.ends_at, r.source, r.label, r.value) for r in rows if r.type == "sleep"),
        zone,
    )
    hrv = nightly_mean(((r.starts_at, r.source, r.value) for r in rows if r.type == "hrv"), zone)
    resting = nightly_mean(
        ((r.starts_at, r.source, r.value) for r in rows if r.type == "resting_hr"),
        zone,
        by_night=False,
    )

    def window(values: Nights) -> Nights:
        return {day: v for day, v in values.items() if start <= day <= end}

    return window(sleep), window(hrv), window(resting)
