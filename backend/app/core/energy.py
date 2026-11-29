"""Trend masy ciała i adaptacyjne zapotrzebowanie energetyczne (dokumentacja 6.4)."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta

KCAL_PER_KG = 7700.0


def weight_trend(weights: Mapping[date, float], window: int = 7) -> dict[date, float]:
    """Średnia z pomiarów z ostatnich `window` dni kalendarzowych.

    Trend jest liczony tylko dla dni z pomiarem; dni bez pomiaru nie są uzupełniane.
    """
    trend: dict[date, float] = {}
    for day in sorted(weights):
        recent = [w for d, w in weights.items() if timedelta(0) <= day - d < timedelta(days=window)]
        trend[day] = sum(recent) / len(recent)
    return trend


FRESH_DAYS = 7  # starszy ostatni pomiar nie mówi, ile ważysz teraz
RATE_MIN_GAP = 10
RATE_MAX_GAP = 21
RATE_MIN_POINTS = 4


@dataclass(frozen=True)
class WeightRate:
    trend_kg: float
    per_week: float | None  # None, gdy pomiarów jest za mało na tempo


def weight_rate(weights: Mapping[date, float], end: date) -> WeightRate | None:
    """Trend na `end` i jego zmiana na tydzień z ok. 14 dni. None bez świeżego pomiaru."""
    trend = weight_trend({d: w for d, w in weights.items() if d <= end})
    if not trend:
        return None
    last = max(trend)
    if (end - last).days > FRESH_DAYS:
        return None
    earlier = [d for d in trend if RATE_MIN_GAP <= (last - d).days <= RATE_MAX_GAP]
    if not earlier:
        return WeightRate(trend[last], None)
    base = min(earlier, key=lambda d: abs((last - d).days - 14))
    if sum(1 for d in trend if base <= d <= last) < RATE_MIN_POINTS:
        return WeightRate(trend[last], None)
    return WeightRate(trend[last], (trend[last] - trend[base]) / (last - base).days * 7)


@dataclass(frozen=True)
class TdeeEstimate:
    tdee_kcal: float
    mean_intake_kcal: float
    trend_change_kg: float
    days: int
    logged_days: int


def adaptive_tdee(
    intake_kcal: Mapping[date, float],
    trend: Mapping[date, float],
    min_days: int = 14,
    max_days: int = 21,
    min_logged_share: float = 0.8,
) -> TdeeEstimate | None:
    """Zapotrzebowanie = średnie spożycie − (zmiana trendu wagi × 7700 kcal/kg ÷ liczba dni).

    Zwraca None, gdy okno jest krótsze niż `min_days` albo zalogowano mniej niż
    `min_logged_share` dni: z dziurawego dziennika wychodzi zaniżone zapotrzebowanie.
    """
    if len(trend) < 2:
        return None
    end = max(trend)
    start = min((d for d in trend if end - d <= timedelta(days=max_days)), default=end)
    days = (end - start).days
    if days < min_days:
        return None
    logged = [kcal for d, kcal in intake_kcal.items() if start < d <= end and kcal > 0]
    if len(logged) < min_logged_share * days:
        return None
    mean_intake = sum(logged) / len(logged)
    change = trend[end] - trend[start]
    return TdeeEstimate(
        tdee_kcal=mean_intake - change * KCAL_PER_KG / days,
        mean_intake_kcal=mean_intake,
        trend_change_kg=change,
        days=days,
        logged_days=len(logged),
    )
