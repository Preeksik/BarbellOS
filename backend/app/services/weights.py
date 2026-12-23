"""Pomiary masy ciała z bazy, scalone w jeden na dzień (`core/meet_weight.py`)."""

import datetime as dt
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import season
from app.core.meet_weight import Measurement, daily_average, merge_weights, session_weights
from app.db.models import BodyWeight, HealthSample


def load_weights(
    db: Session,
    user_id: int,
    season_weeks: list[season.WeekSlot],
    logs: dict[str, dict],
    start: dt.date,
    end: dt.date,
    zone: ZoneInfo,
) -> dict[dt.date, Measurement]:
    """Pomiary od `start` do `end` włącznie. Bez planu treningowego przekaż puste kolekcje."""
    first = dt.datetime.combine(start, dt.time(), zone)
    last = dt.datetime.combine(end + dt.timedelta(days=1), dt.time(), zone)
    manual = {
        row.date: row.kg
        for row in db.scalars(
            select(BodyWeight).where(
                BodyWeight.user_id == user_id, BodyWeight.date >= start, BodyWeight.date <= end
            )
        )
    }
    samples = [
        (s.starts_at, s.value)
        for s in db.scalars(
            select(HealthSample).where(
                HealthSample.user_id == user_id,
                HealthSample.type == "weight",
                HealthSample.starts_at >= first,
                HealthSample.starts_at < last,
            )
        )
        if s.value and s.unit in (None, "", "kg")
    ]
    from_sessions = session_weights(season.all_sessions(season_weeks), logs, zone)
    merged = merge_weights(manual, daily_average(samples, zone), from_sessions)
    return {day: m for day, m in merged.items() if start <= day <= end}
