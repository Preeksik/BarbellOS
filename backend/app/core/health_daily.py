"""Dane z Apple Zdrowie w podziale na dni (etap 3, 02.12.2026): kroki i średnia do profilu.

Kroki zapisuje kilka urządzeń naraz (iPhone, a potem opaska przez Zepp). Suma wszystkich
próbek liczyłaby te same kroki dwa razy, więc dzień ma wartość z jednego źródła: tego,
które naliczyło najwięcej. Skrót może też wysłać gotową sumę dnia policzoną przez Zdrowie
(„Grupuj według: dzień"); Zdrowie samo usuwa wtedy powtórzenia, więc ta suma wygrywa.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

DAY_SOURCE = "health_day"  # źródło próbek z sumą dnia policzoną przez Zdrowie
STEPS_WINDOW_DAYS = 28
MIN_STEP_DAYS = 7  # mniej dni z krokami: średnia z profilu zostaje wpisana ręcznie


def daily_steps(samples: Iterable[tuple[datetime, str, float]], zone: ZoneInfo) -> dict[date, int]:
    """Kroki na dzień z próbek (początek, źródło, wartość)."""
    per_source: dict[date, dict[str, float]] = {}
    for starts_at, source, value in samples:
        day = starts_at.astimezone(zone).date()
        sums = per_source.setdefault(day, {})
        sums[source] = sums.get(source, 0.0) + value
    out = {}
    for day, sums in per_source.items():
        total = sums[DAY_SOURCE] if DAY_SOURCE in sums else max(sums.values())
        out[day] = round(total)
    return dict(sorted(out.items()))


@dataclass(frozen=True)
class StepsAverage:
    average: int
    days: int  # z ilu dni


def steps_average(
    daily: Mapping[date, int],
    today: date,
    window: int = STEPS_WINDOW_DAYS,
    min_days: int = MIN_STEP_DAYS,
) -> StepsAverage | None:
    """Średnia z pełnych dni okna (bez dzisiejszego, który jeszcze trwa).

    Dzień bez kroków to zwykle dzień bez telefonu albo bez wysyłki, a nie dzień w łóżku,
    więc nie zaniża średniej.
    """
    start = today - timedelta(days=window)
    values = [steps for day, steps in daily.items() if start <= day < today and steps > 0]
    if len(values) < min_days:
        return None
    return StepsAverage(round(sum(values) / len(values)), len(values))
