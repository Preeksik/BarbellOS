"""Tętno w ciągu dnia, saturacja i energia aktywna z Apple Zdrowie (26.12.2026).

Opaska mierzy tętno bez przerwy, więc surowy zapis to tysiące liczb dziennie. Serwer
zapisuje średnie z 10 minut: najwyżej 144 na dzień, a trening nadal widać na wykresie.
Saturacja jest zapisywana tak samo; pojedynczy błędny odczyt nie zaniża wtedy wyniku.

Energia aktywna z opaski to szacunek z dużym błędem. Jest tylko informacją i nie wpływa
na cel kalorii (dokumentacja 6.6).
"""

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from statistics import mean
from zoneinfo import ZoneInfo

from app.core.health_daily import daily_steps
from app.core.health_ingest import IngestError, Sample

BUCKET = timedelta(minutes=10)
KJ_PER_KCAL = 4.184
# Wartości poza zakresem to błąd odczytu albo zła jednostka w skrócie.
_RANGES = {"heart_rate": (25.0, 240.0), "spo2": (50.0, 100.0)}
_HINTS = {
    "heart_rate": "Żadna wartość nie wygląda na tętno (25–240 na minutę). Jednostka: count/min.",
    "spo2": "Żadna wartość nie wygląda na saturację (50–100%). Jednostka: %.",
}

Row = tuple[datetime, str, float]  # początek, źródło, wartość


def _bucket_start(at: datetime) -> datetime:
    utc = at.astimezone(UTC)
    return utc - timedelta(
        minutes=utc.minute % 10, seconds=utc.second, microseconds=utc.microsecond
    )


def _plausible(kind: str, value: float | None) -> float | None:
    if value is None:
        return None
    if kind == "spo2" and value <= 1:
        value *= 100  # Zdrowie trzyma saturację jako ułamek: 0,97
    low, high = _RANGES[kind]
    return value if low <= value <= high else None


def condense(samples: Sequence[Sample]) -> list[Sample]:
    """Tętno i saturacja jako średnie z 10 minut; pozostałe typy bez zmian.

    Skrót wysyła „ostatnie N dni”, więc pierwszy przedział bywa ucięty w środku. Taki
    kawałek jest pomijany, żeby nie nadpisał pełnej średniej z poprzedniej wysyłki.
    """
    if not samples or samples[0].type not in _RANGES:
        return list(samples)
    kind = samples[0].type
    groups: dict[datetime, list[float]] = {}
    for s in samples:
        value = _plausible(kind, s.value)
        if value is not None:
            groups.setdefault(_bucket_start(s.starts_at), []).append(value)
    if not groups:
        raise IngestError(_HINTS[kind])
    first = min(s.starts_at for s in samples)
    if len(groups) > 1 and first.astimezone(UTC) != _bucket_start(first):
        groups.pop(_bucket_start(first), None)
    return [
        replace(samples[0], starts_at=at, ends_at=at + BUCKET, value=round(mean(values), 1))
        for at, values in sorted(groups.items())
    ]


def _by_day(rows: Iterable[Row], zone: ZoneInfo) -> dict[date, list[tuple[datetime, float]]]:
    """Dni w strefie użytkownika; każdy z jednego źródła, tego z największą liczbą próbek."""
    days: dict[date, list[Row]] = {}
    for at, source, value in rows:
        local = at.astimezone(zone)
        days.setdefault(local.date(), []).append((local, source, value))
    out = {}
    for day, items in sorted(days.items()):
        counts = Counter(source for _, source, _ in items)
        main = max(sorted(counts), key=counts.__getitem__)
        out[day] = sorted((at, value) for at, source, value in items if source == main)
    return out


# ---------------------------------------------------------------- tętno


@dataclass(frozen=True)
class HeartPoint:
    minute: int  # od północy, według zegara użytkownika
    bpm: int


@dataclass(frozen=True)
class HeartDay:
    average: int
    low: HeartPoint
    high: HeartPoint
    points: list[HeartPoint]  # co 10 minut, tylko tam, gdzie był pomiar
    hours: list[HeartPoint]  # średnia każdej godziny z pomiarem


def heart_days(rows: Iterable[Row], zone: ZoneInfo) -> dict[date, HeartDay]:
    out = {}
    for day, items in _by_day(rows, zone).items():
        points = [HeartPoint(at.hour * 60 + at.minute, round(v)) for at, v in items]
        hours: dict[int, list[float]] = {}
        for at, value in items:
            hours.setdefault(at.hour, []).append(value)
        out[day] = HeartDay(
            average=round(mean(v for _, v in items)),
            low=min(points, key=lambda p: p.bpm),
            high=max(points, key=lambda p: p.bpm),
            points=points,
            hours=[HeartPoint(h * 60, round(mean(v))) for h, v in sorted(hours.items())],
        )
    return out


# ---------------------------------------------------------------- saturacja i energia


@dataclass(frozen=True)
class Spo2Day:
    average: int
    low: int  # najniższa średnia z 10 minut


def spo2_days(rows: Iterable[Row], zone: ZoneInfo) -> dict[date, Spo2Day]:
    return {
        day: Spo2Day(round(mean(v for _, v in items)), round(min(v for _, v in items)))
        for day, items in _by_day(rows, zone).items()
    }


def energy_days(
    rows: Iterable[tuple[datetime, str, float, str | None]], zone: ZoneInfo
) -> dict[date, int]:
    """Energia aktywna (kcal) na dzień z próbek (początek, źródło, wartość, jednostka).

    Jak kroki: gotowa suma dnia ze Zdrowia wygrywa, a bez niej liczy się jedno źródło.
    Dzień z zerem to dzień bez pomiaru („Wypełnij brakujące” w skrócie), a nie bez ruchu.
    """
    kcal = (
        (at, source, value / KJ_PER_KCAL if (unit or "").strip().lower() == "kj" else value)
        for at, source, value, unit in rows
    )
    return {day: total for day, total in daily_steps(kcal, zone).items() if total > 0}
