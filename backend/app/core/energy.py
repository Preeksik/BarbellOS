"""Trend masy ciała i adaptacyjne zapotrzebowanie energetyczne (dokumentacja 6.4)."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median

from app.core.text_pl import num

KCAL_PER_KG = 7700.0
# Dzień z jedzeniem poniżej połowy typowego to zwykle dzień zapisany do połowy (np. dziś
# po śniadaniu albo zapomniana kolacja), a nie prawdziwy post: zaniżałby zapotrzebowanie.
INCOMPLETE_SHARE = 0.5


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

    Zwraca None, gdy okno jest krótsze niż `min_days` albo pełnych dni w dzienniku jest
    mniej niż `min_logged_share`: z dziurawego dziennika wychodzi zaniżone zapotrzebowanie.
    Dni zapisane do połowy (`INCOMPLETE_SHARE` mediany) nie liczą się jako pełne.
    """
    if len(trend) < 2:
        return None
    end = max(trend)
    start = min((d for d in trend if end - d <= timedelta(days=max_days)), default=end)
    days = (end - start).days
    if days < min_days:
        return None
    logged = [kcal for d, kcal in intake_kcal.items() if start < d <= end and kcal > 0]
    if logged:
        typical = median(logged)
        logged = [kcal for kcal in logged if kcal >= INCOMPLETE_SHARE * typical]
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


# ---------- zapotrzebowanie w planie (02.12.2026) ----------

BLEND_FULL_DAYS = 28  # od tylu dni danych plan bierze samo zapotrzebowanie z danych
MAX_GAP_SHARE = 0.3  # większa różnica od wzoru to zwykle niepełny dziennik


@dataclass(frozen=True)
class TdeeBlend:
    tdee_kcal: float  # to, czego używa plan
    formula_kcal: float
    estimate: TdeeEstimate | None
    data_share: float  # część z danych: 0 = sam wzór, 1 = same dane
    note: str | None  # zdanie do planu: skąd zapotrzebowanie
    warning: str | None = None


def blend_tdee(formula: float, estimate: TdeeEstimate | None) -> TdeeBlend:
    """Zapotrzebowanie do planu: wzór łączony z danymi, im więcej dni, tym więcej danych.

    Po 14 dniach pół na pół, po 28 dniach same dane. Szum dziennej wagi (woda, jelita)
    potrafi przesunąć wynik z dwóch tygodni o kilkaset kcal, dlatego dane wchodzą stopniowo.
    """
    if estimate is None:
        return TdeeBlend(formula, formula, None, 0.0, None)
    adaptive = estimate.tdee_kcal
    if abs(adaptive - formula) > MAX_GAP_SHARE * formula:
        return TdeeBlend(
            formula,
            formula,
            estimate,
            0.0,
            None,
            f"Zapotrzebowanie z wagi i dziennika ({num(round(adaptive, -1))} kcal) różni się od "
            f"wzoru ({num(round(formula, -1))} kcal) o ponad {num(MAX_GAP_SHARE * 100)}%. "
            "Zwykle to niepełny dziennik albo zmiana wody w ciele, więc plan zostaje przy wzorze.",
        )
    share = min(1.0, estimate.days / BLEND_FULL_DAYS)
    tdee = formula + (adaptive - formula) * share
    return TdeeBlend(
        tdee,
        formula,
        estimate,
        share,
        f"Zapotrzebowanie z Twojej wagi i dziennika z {estimate.days} dni: "
        f"{num(round(adaptive, -1))} kcal "
        f"(średnio jesz {num(round(estimate.mean_intake_kcal, -1))} kcal, "
        f"trend wagi {_signed(estimate.trend_change_kg)} kg). Plan łączy je ze wzorem: "
        f"{num(share * 100)}% danych, {num(100 - share * 100)}% wzoru = {num(round(tdee))} kcal.",
    )


def _signed(value: float) -> str:
    text = num(value, 1)
    return text if text.startswith("-") or text == "0" else f"+{text}"
