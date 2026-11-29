"""Waga na start (30.11.2026, dokumentacja 7.4): pomiary, różnica do limitu, tydzień startowy.

Granice są tutaj, w kodzie, a nie w poleceniu dla modelu. Wartości tygodnia startowego
(jedzenie, sód, płyny) wpisuje użytkownik: aplikacja ich nie proponuje i nie liczy
(AGENTS.md, zasada 9).
"""

import datetime as dt
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal
from zoneinfo import ZoneInfo

from app.core.profile import MAX_LOSS_SHARE_PER_WEEK
from app.core.season import SessionSlot, number, performed_date
from app.core.text_pl import num

Source = Literal["manual", "health", "session"]
State = Literal["past", "no_weight", "within", "early", "diet", "fast", "final", "beyond"]

WARNING_DAYS = 56  # od 8 tygodni przed startem różnica jest ostrzeżeniem
LAST_DAYS = 7
DEFAULT_THRESHOLD = 2.0  # % masy ciała, do potwierdzenia z trenerem
THRESHOLD_RANGE = (0.5, 5.0)
WEIGHT_RANGE = (30.0, 250.0)

# Pola szablonu na każdy dzień. Same nazwy: wartości wpisuje użytkownik.
FIELDS: dict[str, str] = {
    "food": "Jedzenie",
    "sodium": "Sód",
    "fluids": "Płyny",
    "after": "Po ważeniu",
}
BEYOND_OPTIONS = (
    "Start w wyższej kategorii wagowej.",
    "Decyzja razem z trenerem.",
)


# ---------------------------------------------------------------- pomiary


@dataclass(frozen=True)
class Measurement:
    kg: float
    source: Source


def merge_weights(
    manual: Mapping[dt.date, float],
    health: Mapping[dt.date, float],
    session: Mapping[dt.date, float],
) -> dict[dt.date, Measurement]:
    """Jeden pomiar na dzień: wpis ręczny, potem Apple Zdrowie, potem wpis z treningu."""
    out: dict[dt.date, Measurement] = {}
    layers: tuple[tuple[Source, Mapping[dt.date, float]], ...] = (
        ("manual", manual),
        ("health", health),
        ("session", session),
    )
    for source, values in layers:
        for day, kg in values.items():
            out.setdefault(day, Measurement(kg, source))
    return dict(sorted(out.items()))


def daily_average(
    samples: Iterable[tuple[dt.datetime, float]], zone: ZoneInfo
) -> dict[dt.date, float]:
    """Próbki z Apple Zdrowie: średnia z dnia w strefie użytkownika."""
    by_day: dict[dt.date, list[float]] = {}
    for at, kg in samples:
        by_day.setdefault(at.astimezone(zone).date(), []).append(kg)
    return {day: sum(values) / len(values) for day, values in by_day.items()}


def session_weights(
    sessions: Iterable[SessionSlot], logs: Mapping[str, Mapping], zone: ZoneInfo
) -> dict[dt.date, float]:
    """Masa ciała wpisana przy treningu, na dzień treningu."""
    out: dict[dt.date, float] = {}
    for slot in sessions:
        log = logs.get(slot.key) or {}
        kg, at = number(log.get("bodyweight")), log.get("at")
        if kg:
            out[performed_date(slot.date, at.astimezone(zone).date() if at else None)] = kg
    return out


def weight_errors(kg: float, day: dt.date, today: dt.date) -> list[str]:
    errors = []
    low, high = WEIGHT_RANGE
    if not low <= kg <= high:
        errors.append(f"Masa ciała musi być między {num(low)} a {num(high)} kg.")
    # Telefon może być w innej strefie niż serwer, stąd dzień zapasu.
    if day > today + dt.timedelta(days=1):
        errors.append("Nie można wpisać wagi z przyszłości.")
    return errors


# ---------------------------------------------------------------- waga na start


@dataclass(frozen=True)
class StartStatus:
    state: State
    meet_date: dt.date
    days: int
    limit_kg: float
    trend_kg: float | None
    over_kg: float | None  # dodatnie = powyżej limitu
    pace_needed: float | None  # kg na tydzień, gdy trend jest powyżej limitu
    max_pace: float | None  # 1% masy ciała na tydzień
    projected_kg: float | None  # trend w dniu startu przy obecnym tempie
    warnings_from: dt.date
    message: str
    options: tuple[str, ...] = ()


def start_status(
    trend_kg: float | None,
    rate_week: float | None,
    meet_date: dt.date,
    limit_kg: float,
    today: dt.date,
    threshold_percent: float = DEFAULT_THRESHOLD,
) -> StartStatus:
    """Gdzie jest trend masy ciała względem limitu kategorii."""
    days = (meet_date - today).days
    over = None if trend_kg is None else trend_kg - limit_kg
    pace = max_pace = projected = None
    options: tuple[str, ...] = ()
    limit = num(limit_kg, 1)
    if trend_kg is not None:
        max_pace = MAX_LOSS_SHARE_PER_WEEK * trend_kg
        if over > 0 and days > 0:
            pace = over / days * 7
        if rate_week is not None and 0 < days <= WARNING_DAYS:
            projected = trend_kg + rate_week * days / 7

    if days < 0:
        state: State = "past"
        message = "Start już się odbył. Nową datę zawodów ustawisz w Treningu, w zakładce Start."
    elif trend_kg is None:
        state = "no_weight"
        message = "Wpisz poranną wagę, żeby zobaczyć, ile brakuje do limitu."
    elif over <= 0:
        state = "within"
        message = (
            f"{_when(days)}, trend mieści się w limicie {limit} kg (zapas {num(-over, 1)} kg)."
        )
    elif days <= LAST_DAYS:
        base = f"{_when(days)}, trend jest {num(over, 1)} kg powyżej limitu {limit} kg."
        if over > threshold_percent / 100 * trend_kg:
            state, options = "beyond", BEYOND_OPTIONS
            message = (
                f"{base} To więcej, niż obejmuje szablon tygodnia startowego "
                f"(próg {num(threshold_percent, 1)}% masy ciała): start w wyższej kategorii "
                "albo decyzja z trenerem."
            )
        else:
            state = "final"
            message = (
                f"{base} To mieści się w szablonie tygodnia startowego "
                f"(próg {num(threshold_percent, 1)}% masy ciała)."
            )
    else:
        message = (
            f"{_when(days)}, trend jest {num(over, 1)} kg powyżej limitu {limit} kg: "
            f"samą dietą trzeba średnio {num(pace, 2)} kg na tydzień."
        )
        if pace > max_pace:
            message += (
                f" To szybciej niż {num(MAX_LOSS_SHARE_PER_WEEK * 100)}% masy ciała na tydzień, "
                "czyli więcej, niż dopuszcza plan żywieniowy."
            )
        state = "early" if days > WARNING_DAYS else "fast" if pace > max_pace else "diet"
    return StartStatus(
        state=state,
        meet_date=meet_date,
        days=days,
        limit_kg=limit_kg,
        trend_kg=trend_kg,
        over_kg=over,
        pace_needed=pace,
        max_pace=max_pace,
        projected_kg=projected,
        warnings_from=meet_date - dt.timedelta(days=WARNING_DAYS),
        message=message,
        options=options,
    )


def _when(days: int) -> str:
    if days == 0:
        return "Start dziś"
    return f"Do startu {days} {'dzień' if days == 1 else 'dni'}"


# ---------------------------------------------------------------- tydzień startowy


@dataclass(frozen=True)
class TemplateDay:
    days_before: int
    target_kg: float | None
    texts: Mapping[str, str]  # klucze z FIELDS; puste pola pominięte


@dataclass(frozen=True)
class PlanItem:
    field: str
    label: str
    text: str
    done: bool


@dataclass(frozen=True)
class PlanDay:
    date: dt.date
    days_before: int
    target_kg: float | None
    weight_kg: float | None
    diff_kg: float | None  # poranna waga minus plan na ten dzień
    items: tuple[PlanItem, ...]


def template_errors(days: Sequence[TemplateDay], threshold_percent: float) -> list[str]:
    errors = []
    low, high = THRESHOLD_RANGE
    if not low <= threshold_percent <= high:
        errors.append(f"Próg musi być między {num(low, 1)} a {num(high)}% masy ciała.")
    seen = [d.days_before for d in days]
    if len(set(seen)) != len(seen) or any(not 0 <= n <= LAST_DAYS for n in seen):
        errors.append(f"Szablon ma po jednym dniu, od {LAST_DAYS} dni przed startem do startu.")
    low, high = WEIGHT_RANGE
    if any(d.target_kg is not None and not low <= d.target_kg <= high for d in days):
        errors.append(f"Waga w planie musi być między {num(low)} a {num(high)} kg.")
    return errors


def plan_days(
    template: Sequence[TemplateDay],
    meet_date: dt.date,
    weights: Mapping[dt.date, Measurement],
    checks: Iterable[tuple[dt.date, str]],
) -> list[PlanDay]:
    """Szablon rozłożony na daty przed startem, z odhaczeniami i poranną wagą.

    Waga z wpisu przy treningu nie jest poranna, więc się tu nie liczy.
    """
    done = set(checks)
    out = []
    for day in sorted(template, key=lambda d: -d.days_before):
        items = tuple(
            PlanItem(key, label, day.texts[key], False)
            for key, label in FIELDS.items()
            if day.texts.get(key)
        )
        if not items and day.target_kg is None:
            continue
        when = meet_date - dt.timedelta(days=day.days_before)
        measured = weights.get(when)
        kg = measured.kg if measured and measured.source != "session" else None
        out.append(
            PlanDay(
                date=when,
                days_before=day.days_before,
                target_kg=day.target_kg,
                weight_kg=kg,
                diff_kg=kg - day.target_kg if kg and day.target_kg is not None else None,
                items=tuple(
                    PlanItem(i.field, i.label, i.text, (when, i.field) in done) for i in items
                ),
            )
        )
    return out
