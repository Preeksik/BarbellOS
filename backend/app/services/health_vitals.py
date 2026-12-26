"""Tętno, saturacja i energia aktywna na dzień z próbek w bazie (`core/vitals.py`)."""

import datetime as dt
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.vitals import HeartDay, Spo2Day, energy_days, heart_days, spo2_days
from app.db.models import HealthSample


@dataclass(frozen=True)
class Vitals:
    heart: dict[dt.date, HeartDay]
    spo2: dict[dt.date, Spo2Day]
    energy: dict[dt.date, int]


def load_vitals(db: Session, user_id: int, start: dt.date, end: dt.date, zone: ZoneInfo) -> Vitals:
    """Dni od `start` do `end` włącznie, w strefie użytkownika."""
    first = dt.datetime.combine(start, dt.time(), zone)
    last = dt.datetime.combine(end + dt.timedelta(days=1), dt.time(), zone)
    rows = db.execute(
        select(
            HealthSample.type,
            HealthSample.starts_at,
            HealthSample.source,
            HealthSample.value,
            HealthSample.unit,
        ).where(
            HealthSample.user_id == user_id,
            HealthSample.type.in_(("heart_rate", "spo2", "active_energy")),
            HealthSample.starts_at >= first,
            HealthSample.starts_at < last,
            HealthSample.value.is_not(None),
        )
    ).all()

    def of(kind: str) -> list[tuple[dt.datetime, str, float]]:
        return [(r.starts_at, r.source, r.value) for r in rows if r.type == kind]

    return Vitals(
        heart=heart_days(of("heart_rate"), zone),
        spo2=spo2_days(of("spo2"), zone),
        energy=energy_days(
            ((r.starts_at, r.source, r.value, r.unit) for r in rows if r.type == "active_energy"),
            zone,
        ),
    )
