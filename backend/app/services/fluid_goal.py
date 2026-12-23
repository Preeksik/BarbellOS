"""Cel płynów na kolejne dni (4.13): wspólny dla kafelka Płyny i Coacha (7.3).

Wczytuje masę ciała raz na cały zakres, a liczy z `core/fluids.py`: każdy dzień widzi
tylko pomiary z 35 dni do siebie, więc wynik jest ten sam co przy pytaniu o jeden dzień.
"""

import datetime as dt
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.api.profile import PROFILE_ID
from app.api.training import Loaded
from app.api.weight import weights_for
from app.core.energy import weight_rate
from app.core.fluids import fluid_goal_ml, meet_week_days_before, training_extra_ml
from app.core.meet_weight import LAST_DAYS
from app.core.season import SessionSlot, training_on
from app.db.models import UserProfile

WEIGHT_WINDOW_DAYS = 35  # trend z 7 dni i zapas na przerwę w ważeniu, jak w profilu


@dataclass(frozen=True)
class DayFluidGoal:
    goal_ml: float | None  # brak: tydzień startowy albo brak masy ciała
    body_kg: float | None
    source: str | None  # „trend z pomiarów” albo „z Profilu”
    meet_days_before: int | None  # dzień tygodnia startowego: ile dni do startu
    sessions: list[SessionSlot]  # treningi dnia (z przełożeniem)
    training_ml: float  # dodatek na trening (0: dzień bez treningu)


def fluid_goals(
    db: Session,
    user_id: int,
    data: Loaded | None,
    start: dt.date,
    end: dt.date,
    zone: ZoneInfo,
) -> dict[dt.date, DayFluidGoal]:
    """Cel płynów konta na każdy dzień od `start` do `end` włącznie."""
    first = start - dt.timedelta(days=WEIGHT_WINDOW_DAYS)
    measured = weights_for(db, user_id, data, first, end, zone)
    weights = {d: m.kg for d, m in measured.items()}
    profile = db.get(UserProfile, PROFILE_ID)
    profile_kg = profile.weight_kg if profile else None
    out = {}
    for i in range((end - start).days + 1):
        day = start + dt.timedelta(days=i)
        before = meet_week_days_before(day, data.meet if data else None, LAST_DAYS)
        if before is not None:
            out[day] = DayFluidGoal(None, None, None, before, [], 0.0)
            continue
        window = {
            d: kg
            for d, kg in weights.items()
            if day - dt.timedelta(days=WEIGHT_WINDOW_DAYS) <= d <= day
        }
        rate = weight_rate(window, day)
        if rate is not None:
            kg, source = round(rate.trend_kg, 1), "trend z pomiarów"
        elif profile_kg is not None:
            kg, source = profile_kg, "z Profilu"
        else:
            out[day] = DayFluidGoal(None, None, None, None, [], 0.0)
            continue
        # Trening dnia z przełożeniem; zapisany liczy się w dniu, w którym go zrobiono.
        sessions = training_on(data.season, data.logs, day, zone) if data else []
        extra = training_extra_ml(s.day.get("minutes") for s in sessions) if sessions else 0.0
        out[day] = DayFluidGoal(fluid_goal_ml(kg, extra), kg, source, None, sessions, extra)
    return out
