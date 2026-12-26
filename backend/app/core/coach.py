"""Coach (etap 5, 29.11.2026): fakty dnia i tygodnia oraz kontrola tekstu modelu.

Wszystkie liczby powstają tutaj. Model dostaje gotowe zdania i tylko je komentuje
(AGENTS.md, zasada 1). `text_problems` pilnuje tego w kodzie: liczba, której nie ma
w faktach, i tematy spoza zakresu (dokumentacja 7) odrzucają odpowiedź.

Progi są stałymi w jednym miejscu. [ZAŁOŻENIE] Wartości startowe, do skalibrowania.
Zależności między modułami opisują współwystępowanie, nie przyczynę.
"""

import datetime as dt
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from statistics import mean
from typing import Literal

from app.core.caffeine import DAILY_LIMIT_MG
from app.core.energy import TdeeEstimate, weight_rate
from app.core.health_daily import MIN_STEP_DAYS, STEPS_WINDOW_DAYS
from app.core.meet_weight import DEFAULT_THRESHOLD, start_status
from app.core.recovery import duration_text, recovery
from app.core.season import LiftPoint
from app.core.text_pl import num, signed
from app.core.training import round_to_step
from app.core.vitals import HeartDay, Spo2Day

Area = Literal["diet", "training", "weight", "health", "link"]
Kind = Literal["info", "good", "warn"]
LIFT_NAMES = {"S": "Przysiad", "B": "Ława", "D": "Martwy ciąg"}

WEEK_DAYS = 7
HISTORY_DAYS = 28
MIN_LOGGED_DAYS = 4  # mniej zalogowanych dni: średnia tygodnia niewiele mówi
KCAL_OFF_SHARE = 0.10
PROTEIN_OK_SHARE = 0.95  # dzień z białkiem od 95% celu liczy się jako trafiony
DAY_GAP_KCAL = 250.0  # różnica dni treningowych i wolnych, o której warto powiedzieć
MIN_GROUP = 2  # najmniej dni w grupie przy porównaniu w tygodniu
RPE_OVER = 0.5
MIN_RPE_SETS = 3
LINK_GAP_KCAL = 300.0
MIN_LINK_GROUP = 3  # najmniej sesji w grupie przy zależności RPE i jedzenia
MICRO_LOW_PERCENT = 70.0
MICRO_MAX_MISSING = 0.3  # przy większych brakach danych niskie pokrycie to brak wiedzy
MICRO_LIMIT = 3
MICRO_SKIP = {"sodium"}  # niski sód w dzienniku to zwykle niewpisana sól
PACE_TOLERANCE = 0.2  # kg na tydzień
MIN_STEP_WEEK_DAYS = 4  # mniej dni z krokami w tygodniu: średnia niewiele mówi
STEPS_CHANGE_SHARE = 0.2  # zmiana średniej kroków tydzień do tygodnia, o której warto powiedzieć
MIN_VITALS_DAYS = 4  # mniej dni z pomiarem tętna, saturacji albo energii: bez średniej tygodnia
MIN_RECOVERY_MORNINGS = 3  # tyle poranków z oceną regeneracji w tygodniu, żeby je podsumować
FLUID_OK_SHARE = 0.9  # dzień z płynami od 90% celu liczy się jako trafiony
FLUID_GAP_ML = 300.0  # niedobór płynów w dni treningowe albo wolne, o którym warto powiedzieć
# Kofeina „późno”: od 15:00, ok. 8 h przed snem o 23. W badaniu Drake i wsp. (J Clin Sleep Med
# 2013;9(11):1195) 400 mg nawet 6 h przed snem skracało sen o ponad godzinę.
CAFFEINE_LATE = dt.time(15, 0)
SLEEP_GAP_MIN = 20.0  # różnica snu po dniach z późną kofeiną, o której warto ostrzec


@dataclass(frozen=True)
class Fact:
    key: str
    area: Area
    kind: Kind
    text: str
    health: bool = False  # dane zdrowotne: do modelu tylko za zgodą


@dataclass(frozen=True)
class DayInput:
    date: dt.date
    entries: int
    totals: Mapping[str, float]
    goals: Mapping[str, float | None]


@dataclass(frozen=True)
class RpeSet:
    lift: str
    low: float  # zakres z planu
    high: float
    rpe: float  # wpisane


@dataclass(frozen=True)
class SessionInput:
    title: str
    planned: dt.date
    performed: dt.date | None  # None = bez wpisów
    status: str  # none | part | done
    rpe: Sequence[RpeSet] = ()


@dataclass(frozen=True)
class Micro:
    nutrient_id: str
    name: str
    percent_rda: float | None
    share_missing: float


@dataclass(frozen=True)
class Meet:
    date: dt.date
    limit_kg: float
    threshold_percent: float = DEFAULT_THRESHOLD


@dataclass(frozen=True)
class CaffeineInput:
    total_mg: float
    last: dt.time | None  # godzina ostatniej kofeiny (czas lokalny); None = nieznana


@dataclass(frozen=True)
class CoachInput:
    """`days` to 28 dni kończące się `end`, także puste."""

    end: dt.date
    days: Sequence[DayInput]
    sessions: Sequence[SessionInput] = ()
    points: Sequence[LiftPoint] = ()
    micros: Sequence[Micro] = ()
    weights: Mapping[dt.date, float] = field(default_factory=dict)
    tdee: TdeeEstimate | None = None
    pace_kg_week: float | None = None  # ze znakiem: ujemne = redukcja; None = brak profilu
    meet: Meet | None = None
    # Poranna waga i plan z szablonu tygodnia startowego na dzień `end`.
    meet_day: tuple[float, float] | None = None
    # Z Apple Zdrowie: kroki pełnych dni (bez dzisiejszego) oraz sen (minuty), HRV i tętno
    # spoczynkowe na noc (`core/recovery.py`), z zapasem 28 dni przed tygodniem na średnie.
    steps: Mapping[dt.date, int] = field(default_factory=dict)
    sleep: Mapping[dt.date, float] = field(default_factory=dict)
    hrv: Mapping[dt.date, float] = field(default_factory=dict)
    resting_hr: Mapping[dt.date, float] = field(default_factory=dict)
    # Z opaski, pełne dni (bez dzisiejszego): tętno, saturacja i energia aktywna (kcal).
    heart: Mapping[dt.date, HeartDay] = field(default_factory=dict)
    spo2: Mapping[dt.date, Spo2Day] = field(default_factory=dict)
    energy: Mapping[dt.date, int] = field(default_factory=dict)
    # Płyny z „Napojów” (ml) tylko w dni z wpisanym napojem: dzień bez wpisu to brak danych.
    # Cel płynów (4.13) tylko w dni, które go mają: w tygodniu startowym go nie ma (zasada 9),
    # więc nie ma też faktów o płynach.
    fluids: Mapping[dt.date, float] = field(default_factory=dict)
    fluid_goals: Mapping[dt.date, float] = field(default_factory=dict)
    # Kofeina (4.14) tylko w dni, w których była.
    caffeine: Mapping[dt.date, CaffeineInput] = field(default_factory=dict)


# ---------------------------------------------------------------- pomocnicze


def parse_rpe(value: object) -> tuple[float, float] | None:
    """RPE z planu: „8", „8.5-9", „8,5–9". Inny tekst to brak."""
    if value is None:
        return None
    found = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)(?:\s*[-–]\s*(\d+(?:[.,]\d+)?))?\s*", str(value))
    if not found:
        return None
    low = float(found[1].replace(",", "."))
    high = float(found[2].replace(",", ".")) if found[2] else low
    return (low, high) if 1 <= low <= high <= 10 else None


def rpe_over(item: RpeSet) -> float:
    """O ile RPE wyszło poza plan: dodatnie ciężej, ujemne lżej, 0 w zakresie."""
    if item.rpe > item.high:
        return item.rpe - item.high
    return min(0.0, item.rpe - item.low)


def _logged(days: Iterable[DayInput]) -> list[DayInput]:
    return [d for d in days if d.entries > 0]


def _avg_goal(days: Sequence[DayInput], key: str) -> float | None:
    goals = [d.goals.get(key) for d in days]
    known = [g for g in goals if g]
    return mean(known) if known else None


# ---------------------------------------------------------------- dieta


def _diet_week(data: CoachInput, week: Sequence[DayInput]) -> list[Fact]:
    logged = _logged(week)
    if not logged:
        return []
    complete = len(logged) >= MIN_LOGGED_DAYS
    facts = [
        Fact(
            "diet.logged",
            "diet",
            "info" if complete else "warn",
            f"Dziennik: zapisane dni {len(logged)} z {len(week)}."
            + ("" if complete else " To za mało, żeby ufać średniej."),
        )
    ]
    kcal = mean(d.totals["kcal"] for d in logged)
    goal = _avg_goal(logged, "kcal")
    if goal:
        off = (kcal - goal) / goal
        kind: Kind = "warn" if complete and abs(off) > KCAL_OFF_SHARE else "info"
        side = "powyżej" if off >= 0 else "poniżej"
        facts.append(
            Fact(
                "diet.kcal",
                "diet",
                kind,
                f"Kalorie: średnio {num(kcal)} przy celu {num(goal)}, "
                f"czyli {num(abs(off) * 100)}% {side} celu.",
            )
        )
    else:
        facts.append(Fact("diet.kcal", "diet", "info", f"Kalorie: średnio {num(kcal)}, bez celu."))
    with_goal = [d for d in logged if d.goals.get("protein_g")]
    if with_goal:
        protein = mean(d.totals["protein_g"] for d in with_goal)
        hit = sum(
            1 for d in with_goal if d.totals["protein_g"] >= PROTEIN_OK_SHARE * d.goals["protein_g"]
        )
        share = hit / len(with_goal)
        kind = (
            "warn" if complete and share < 0.5 else "good" if complete and share >= 0.8 else "info"
        )
        facts.append(
            Fact(
                "diet.protein",
                "diet",
                kind,
                f"Białko: średnio {num(protein)} g przy celu "
                f"{num(_avg_goal(with_goal, 'protein_g'))} g, "
                f"cel osiągnięty w {hit} z {len(with_goal)} zapisanych dni.",
            )
        )
    if complete:
        fiber_days = [d for d in logged if d.goals.get("fiber_g")]
        if fiber_days:
            fiber, target = (
                mean(d.totals["fiber_g"] for d in fiber_days),
                _avg_goal(fiber_days, "fiber_g"),
            )
            if fiber < 0.8 * target:
                facts.append(
                    Fact(
                        "diet.fiber",
                        "diet",
                        "warn",
                        f"Błonnik: średnio {num(fiber)} g przy celu co najmniej {num(target)} g.",
                    )
                )
        low = sorted(
            (
                m
                for m in data.micros
                if m.percent_rda is not None
                and m.percent_rda < MICRO_LOW_PERCENT
                and m.share_missing <= MICRO_MAX_MISSING
                and m.nutrient_id not in MICRO_SKIP
            ),
            key=lambda m: m.percent_rda,
        )[:MICRO_LIMIT]
        if low:
            listed = ", ".join(f"{m.name} {num(m.percent_rda)}%" for m in low)
            facts.append(
                Fact("diet.micros", "diet", "warn", f"Najniższe pokrycie normy: {listed}.")
            )
    return facts


def _training_days(data: CoachInput) -> set[dt.date]:
    return {s.performed for s in data.sessions if s.performed is not None}


def _training_vs_rest(data: CoachInput, week: Sequence[DayInput]) -> list[Fact]:
    """Czy w dni treningowe jesz inaczej niż w wolne."""
    trained = _training_days(data)
    logged = _logged(week)
    on = [d.totals["kcal"] for d in logged if d.date in trained]
    off = [d.totals["kcal"] for d in logged if d.date not in trained]
    if len(on) < MIN_GROUP or len(off) < MIN_GROUP:
        return []
    gap = mean(on) - mean(off)
    if abs(gap) < DAY_GAP_KCAL:
        return []
    side = "więcej" if gap > 0 else "mniej"
    return [
        Fact(
            "link.training_vs_rest",
            "link",
            "info" if gap > 0 else "warn",
            f"W dni treningowe ({len(on)}) jesz średnio o {num(abs(gap))} kcal {side} "
            f"niż w dni wolne ({len(off)}): {num(mean(on))} i {num(mean(off))} kcal.",
        )
    ]


def _rpe_after_low_food(data: CoachInput) -> list[Fact]:
    """Sesje z RPE ponad plan a kalorie z dnia poprzedniego (ostatnie 28 dni)."""
    kcal = {d.date: d.totals["kcal"] for d in _logged(data.days)}
    hard, rest = [], []
    for s in data.sessions:
        if s.performed is None or not s.rpe:
            continue
        before = kcal.get(s.performed - dt.timedelta(days=1))
        if before is None:
            continue
        (hard if mean(rpe_over(r) for r in s.rpe) >= RPE_OVER else rest).append(before)
    if len(hard) < MIN_LINK_GROUP or len(rest) < MIN_LINK_GROUP:
        return []
    gap = mean(rest) - mean(hard)
    if gap < LINK_GAP_KCAL:
        return []
    return [
        Fact(
            "link.rpe_food",
            "link",
            "warn",
            f"Z ostatnich {HISTORY_DAYS} dni: przed sesjami z RPE ponad plan ({len(hard)}) jadłeś "
            f"dzień wcześniej średnio o {num(gap)} kcal mniej niż przed pozostałymi ({len(rest)}). "
            "To zbieżność, nie dowód przyczyny.",
        )
    ]


# ---------------------------------------------------------------- płyny i kofeina


def _liters(ml: float) -> str:
    return f"{num(ml / 1000, 1)} l"


def _vs_goal(diff_ml: float) -> str:
    """„0,7 l poniżej celu”; różnica poniżej 50 ml to „tyle, ile cel”."""
    if round(abs(diff_ml) / 1000, 1) == 0:
        return "tyle, ile cel"
    return f"{_liters(abs(diff_ml))} {'powyżej' if diff_ml > 0 else 'poniżej'} celu"


def _gap_text(minutes: float) -> str:
    """„45 min”, od godziny „1 h 05 min”."""
    return f"{round(minutes)} min" if round(minutes) < 60 else duration_text(minutes)


def _clock(at: dt.time) -> str:
    return f"{at.hour}:{at.minute:02d}"


def _times(n: int) -> str:
    return "1 raz" if n == 1 else f"{n} razy"


def _fluid_days(data: CoachInput, start: dt.date) -> list[dt.date]:
    """Dni od `start` do `end` z wpisanym napojem i celem płynów."""
    return sorted(
        d
        for d, ml in data.fluids.items()
        if start <= d <= data.end and ml > 0 and data.fluid_goals.get(d)
    )


def _fluids_week(data: CoachInput, start: dt.date) -> list[Fact]:
    days = _fluid_days(data, start)
    if len(days) < MIN_LOGGED_DAYS:
        return []
    drunk = mean(data.fluids[d] for d in days)
    goal = mean(data.fluid_goals[d] for d in days)
    hit = sum(1 for d in days if data.fluids[d] >= FLUID_OK_SHARE * data.fluid_goals[d])
    kind: Kind = "good" if hit == len(days) else "warn" if drunk < FLUID_OK_SHARE * goal else "info"
    facts = [
        Fact(
            "diet.fluids",
            "diet",
            kind,
            f"Płyny: średnio {_liters(drunk)} dziennie z {len(days)} dni z wpisanymi napojami, "
            f"przy celu średnio {_liters(goal)}; cel osiągnięty w {hit} z {len(days)} dni.",
        )
    ]
    trained = _training_days(data)
    on = [data.fluids[d] - data.fluid_goals[d] for d in days if d in trained]
    off = [data.fluids[d] - data.fluid_goals[d] for d in days if d not in trained]
    if len(on) >= MIN_GROUP and len(off) >= MIN_GROUP and -min(mean(on), mean(off)) >= FLUID_GAP_ML:
        facts.append(
            Fact(
                "link.fluids_training",
                "link",
                "warn" if -mean(on) >= FLUID_GAP_ML else "info",
                f"W dni treningowe ({len(on)}) pijesz średnio {_vs_goal(mean(on))}, "
                f"w dni wolne ({len(off)}) {_vs_goal(mean(off))}.",
            )
        )
    return facts


def _fluids_day(data: CoachInput) -> list[Fact]:
    drunk, goal = data.fluids.get(data.end), data.fluid_goals.get(data.end)
    if not drunk or not goal:
        return []
    return [
        Fact(
            "diet.fluids",
            "diet",
            "good" if drunk >= FLUID_OK_SHARE * goal else "warn",
            f"Płyny: {_liters(drunk)} przy celu {_liters(goal)}.",
        )
    ]


def _late(item: CaffeineInput) -> bool:
    return item.last is not None and item.last >= CAFFEINE_LATE


def _caffeine_week(data: CoachInput, start: dt.date) -> list[Fact]:
    week = {d: c for d, c in data.caffeine.items() if start <= d <= data.end and c.total_mg > 0}
    if not week:
        return []
    totals = [c.total_mg for c in week.values()]
    text = (
        f"Kofeina w {len(week)} z {WEEK_DAYS} dni: średnio {num(mean(totals))} mg w dniu "
        f"z kofeiną, najwięcej {num(max(totals))} mg."
    )
    late = [c.last for c in week.values() if _late(c) and c.last is not None]
    if late:
        text += (
            f" Po {_clock(CAFFEINE_LATE)}: {_times(len(late))}, najpóźniej o {_clock(max(late))}."
        )
    over = sum(1 for t in totals if t > DAILY_LIMIT_MG)
    if over:
        text += f" Powyżej {num(DAILY_LIMIT_MG)} mg: {_times(over)}."
    return [Fact("diet.caffeine", "diet", "warn" if over else "info", text)]


def _caffeine_day(data: CoachInput) -> list[Fact]:
    item = data.caffeine.get(data.end)
    if item is None or item.total_mg <= 0:
        return []
    text = f"Kofeina: {num(item.total_mg)} mg"
    if item.last is not None:
        text += f", ostatnia o {_clock(item.last)}"
    over = item.total_mg > DAILY_LIMIT_MG
    text += f", powyżej {num(DAILY_LIMIT_MG)} mg." if over else "."
    return [Fact("diet.caffeine", "diet", "warn" if over or _late(item) else "info", text)]


def _caffeine_sleep(data: CoachInput, start: dt.date) -> list[Fact]:
    """Sen po dniach z kofeiną po 15:00 i po pozostałych dniach (ostatnie 28 dni).

    Noc po dniu D to sen poranka D+1 (`core/recovery.py`). Dzień bez wpisów w dzienniku
    i bez kofeiny to brak danych, a nie dzień bez kofeiny; kofeina bez godziny też odpada.
    """
    logged = {d.date for d in data.days if d.entries > 0}
    late, rest = [], []
    for i in range(HISTORY_DAYS):
        day = data.end - dt.timedelta(days=i)
        night = data.sleep.get(day + dt.timedelta(days=1))
        if night is None:
            continue
        item = data.caffeine.get(day)
        if item is not None and item.total_mg > 0:
            if item.last is None:
                continue
            (late if _late(item) else rest).append(night)
        elif day in logged:
            rest.append(night)
    if len(late) < MIN_LINK_GROUP or len(rest) < MIN_LINK_GROUP:
        return []
    week_late = sum(
        1
        for d, c in data.caffeine.items()
        if start <= d <= data.end and c.total_mg > 0 and _late(c)
    )
    gap = mean(rest) - mean(late)
    when = _clock(CAFFEINE_LATE)
    if abs(gap) < SLEEP_GAP_MIN:
        compared = "spałeś podobnie długo jak"
    else:
        side = "krócej" if gap > 0 else "dłużej"
        compared = f"spałeś średnio o {_gap_text(abs(gap))} {side} niż"
    week = (
        f"W tym tygodniu kofeina po {when}: {_times(week_late)}."
        if week_late
        else f"W tym tygodniu bez kofeiny po {when}."
    )
    return [
        Fact(
            "link.caffeine_sleep",
            "link",
            "warn" if gap >= SLEEP_GAP_MIN else "info",
            f"{week} Z ostatnich {HISTORY_DAYS} dni: w noce po dniach z kofeiną po {when} "
            f"({len(late)}) {compared} po pozostałych ({len(rest)}): "
            f"{duration_text(mean(late))} i {duration_text(mean(rest))}. "
            "To zbieżność, nie dowód przyczyny.",
            health=True,
        )
    ]


# ---------------------------------------------------------------- trening


def _sessions_in(data: CoachInput, start: dt.date, end: dt.date) -> list[SessionInput]:
    return [s for s in data.sessions if start <= s.planned <= end]


def _rpe_fact(sets: Sequence[RpeSet], minimum: int) -> list[Fact]:
    if len(sets) < minimum:
        return []
    over = mean(rpe_over(r) for r in sets)
    if over >= RPE_OVER:
        text = f"RPE bojów średnio o {num(over, 1)} wyżej od planu (wpisy z RPE: {len(sets)})."
        return [Fact("training.rpe", "training", "warn", text)]
    if over <= -RPE_OVER:
        text = f"RPE bojów średnio o {num(-over, 1)} niżej od planu (wpisy z RPE: {len(sets)})."
        return [Fact("training.rpe", "training", "good", text)]
    text = f"RPE bojów zgodne z planem (wpisy z RPE: {len(sets)})."
    return [Fact("training.rpe", "training", "good", text)]


def _training_week(data: CoachInput, start: dt.date) -> list[Fact]:
    facts = []
    due = _sessions_in(data, start, data.end)
    if due:
        done = sum(1 for s in due if s.status == "done")
        part = sum(1 for s in due if s.status == "part")
        text = f"Sesje z planu: zrobione {done} z {len(due)}"
        text += f", częściowo {part}." if part else "."
        kind: Kind = "good" if done == len(due) else "warn" if done + part < len(due) else "info"
        facts.append(Fact("training.sessions", "training", kind, text))
    week_sets = [
        r
        for s in data.sessions
        if s.performed is not None and start <= s.performed <= data.end
        for r in s.rpe
    ]
    facts += _rpe_fact(week_sets, MIN_RPE_SETS)
    for lift, name in LIFT_NAMES.items():
        mine = [p for p in data.points if p.lift == lift]
        current = [p.e1rm for p in mine if start <= p.date <= data.end]
        earlier = [
            p.e1rm for p in mine if start - dt.timedelta(days=HISTORY_DAYS) <= p.date < start
        ]
        if not current:
            continue
        best = round_to_step(max(current))
        text = f"{name}: najlepszy e1RM tygodnia {num(best, 1)} kg"
        if not earlier:
            facts.append(Fact(f"training.e1rm.{lift}", "training", "info", text + "."))
            continue
        change = best - round_to_step(max(earlier))
        side = "więcej" if change >= 0 else "mniej"
        facts.append(
            Fact(
                f"training.e1rm.{lift}",
                "training",
                "good" if change > 0 else "info",
                f"{text}, o {num(abs(change), 1)} kg {side} niż najlepszy "
                f"z {HISTORY_DAYS} dni przed nim.",
            )
        )
    return facts


# ---------------------------------------------------------------- waga


def _weight(data: CoachInput) -> list[Fact]:
    rate = weight_rate(data.weights, data.end)
    if rate is None:
        return []
    facts = []
    if rate.per_week is not None:
        text = (
            f"Trend masy ciała {num(rate.trend_kg, 1)} kg, "
            f"zmiana {signed(rate.per_week)} kg na tydzień"
        )
        kind: Kind = "info"
        if data.pace_kg_week is not None:
            text += f" przy celu {signed(data.pace_kg_week)} kg"
            tolerance = max(PACE_TOLERANCE, abs(data.pace_kg_week) / 2)
            kind = "warn" if abs(rate.per_week - data.pace_kg_week) > tolerance else "good"
        facts.append(Fact("weight.trend", "weight", kind, text + ".", health=True))
    if data.tdee is not None:
        facts.append(
            Fact(
                "weight.tdee",
                "weight",
                "info",
                f"Zapotrzebowanie z {data.tdee.days} dni wagi i dziennika: ok. "
                f"{num(round(data.tdee.tdee_kcal, -1))} kcal.",
                health=True,
            )
        )
    if data.meet is not None and data.meet.date > data.end:
        status = start_status(
            rate.trend_kg,
            rate.per_week,
            data.meet.date,
            data.meet.limit_kg,
            data.end,
            data.meet.threshold_percent,
        )
        if status.state in ("diet", "fast", "final", "beyond"):
            kind = "info" if status.state == "final" else "warn"
            facts.append(Fact("weight.meet", "weight", kind, status.message, health=True))
    return facts


def _meet_day(data: CoachInput) -> list[Fact]:
    """Poranna waga wobec planu z szablonu, który wpisał użytkownik."""
    if data.meet_day is None:
        return []
    kg, target = data.meet_day
    diff = kg - target
    if abs(diff) < 0.05:
        text = f"Poranna waga {num(kg, 1)} kg, zgodnie z planem na ten dzień."
        return [Fact("weight.meet_day", "weight", "good", text, health=True)]
    side = "powyżej" if diff > 0 else "poniżej"
    text = (
        f"Poranna waga {num(kg, 1)} kg, o {num(abs(diff), 1)} kg {side} "
        f"planu na ten dzień ({num(target, 1)} kg)."
    )
    kind: Kind = "warn" if diff > 0 else "info"
    return [Fact("weight.meet_day", "weight", kind, text, health=True)]


# ---------------------------------------------------------------- zdrowie: kroki i regeneracja


def _steps_between(data: CoachInput, start: dt.date, end: dt.date) -> list[int]:
    return [n for day, n in data.steps.items() if start <= day <= end and n > 0]


def _steps_week(data: CoachInput, start: dt.date) -> list[Fact]:
    week = _steps_between(data, start, data.end)
    if len(week) < MIN_STEP_WEEK_DAYS:
        return []
    avg = round(mean(week))
    text = f"Kroki: średnio {num(avg)} dziennie z {len(week)} dni"
    kind: Kind = "info"
    before = _steps_between(
        data, start - dt.timedelta(days=WEEK_DAYS), start - dt.timedelta(days=1)
    )
    if len(before) >= MIN_STEP_WEEK_DAYS:
        prev = round(mean(before))
        change = (avg - prev) / prev
        if abs(change) >= STEPS_CHANGE_SHARE:
            side = "więcej" if change > 0 else "mniej"
            text += f", o {num(abs(avg - prev))} {side} niż tydzień wcześniej ({num(prev)})"
            kind = "good" if change > 0 else "warn"
        else:
            text += f", podobnie jak tydzień wcześniej ({num(prev)})"
    return [Fact("health.steps", "health", kind, text + ".", health=True)]


def _steps_day(data: CoachInput) -> list[Fact]:
    steps = data.steps.get(data.end)
    if not steps:
        return []
    text = f"Kroki: {num(steps)}"
    history = _steps_between(
        data, data.end - dt.timedelta(days=STEPS_WINDOW_DAYS), data.end - dt.timedelta(days=1)
    )
    if len(history) >= MIN_STEP_DAYS:
        text += f", przy średniej {num(round(mean(history)))} z {len(history)} dni przed nim"
    return [Fact("health.steps", "health", "info", text + ".", health=True)]


RECOVERY_TEXT = {
    "green": "pomiary z nocy w normie",
    "yellow": "jeden pomiar z nocy odbiega od normy",
    "red": "kilka pomiarów z nocy odbiega od normy",
}


def _recovery_on(data: CoachInput, day: dt.date):
    return recovery(data.sleep, data.hrv, data.resting_hr, day)


def _recovery_day(data: CoachInput) -> list[Fact]:
    result = _recovery_on(data, data.end)
    if result.state not in RECOVERY_TEXT:
        return []
    details = [
        f"{s.name if s.key == 'hrv' else s.name.lower()} {s.today} (zwykle {s.usual}"
        + (", odbiega)" if s.flagged else ")")
        for s in result.signals
        if s.today and s.usual
    ]
    text = f"Regeneracja rano: {RECOVERY_TEXT[result.state]}: " + ", ".join(details) + "."
    kind: Kind = "good" if result.state == "green" else "warn"
    return [Fact("health.recovery", "health", kind, text, health=True)]


def _mornings(n: int) -> str:
    """„3 poranki”, „5 poranków” (po „wszystkie”)."""
    word = "poranki" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "poranków"
    return f"{n} {word}"


def _recovery_week(data: CoachInput, start: dt.date) -> list[Fact]:
    facts = []
    nights = [v for day, v in data.sleep.items() if start <= day <= data.end]
    if len(nights) >= MIN_RECOVERY_MORNINGS:
        text = f"Sen: średnio {duration_text(mean(nights))} z {len(nights)} nocy."
        facts.append(Fact("health.sleep", "health", "info", text, health=True))
    days = [start + dt.timedelta(days=i) for i in range((data.end - start).days + 1)]
    states = [_recovery_on(data, day).state for day in days]
    rated = [s for s in states if s in RECOVERY_TEXT]
    if len(rated) >= MIN_RECOVERY_MORNINGS:
        off = sum(1 for s in rated if s != "green")
        text = (
            f"Regeneracja: {off} z {len(rated)} poranków z pomiarem odbiegającym od normy."
            if off
            else f"Regeneracja: wszystkie {_mornings(len(rated))} z pomiarami w normie."
        )
        kind: Kind = "good" if off == 0 else "warn" if off * 2 >= len(rated) else "info"
        facts.append(Fact("health.recovery", "health", kind, text, health=True))
    return facts


def _energy_text(kcal: float) -> str:
    """Zaokrąglone do 10: dokładniejsza liczba udawałaby pomiar."""
    return (
        f"{num(round(kcal, -1))} kcal. To szacunek opaski z dużym błędem, "
        "cel kalorii go nie uwzględnia."
    )


def _vitals_week(data: CoachInput, start: dt.date) -> list[Fact]:
    """Średnie tygodnia, bez oceny: aplikacja nie ma dla nich norm."""

    def within(values: Mapping[dt.date, object]) -> list:
        found = [v for day, v in values.items() if start <= day <= data.end]
        return found if len(found) >= MIN_VITALS_DAYS else []

    facts = []
    if heart := within(data.heart):
        text = f"Tętno w ciągu dnia: średnio {num(round(mean(h.average for h in heart)))}/min"
        text += f" z {len(heart)} dni."
        facts.append(Fact("health.heart", "health", "info", text, health=True))
    if spo2 := within(data.spo2):
        text = f"Saturacja z opaski: średnio {num(round(mean(s.average for s in spo2)))}%"
        text += f" z {len(spo2)} dni."
        facts.append(Fact("health.spo2", "health", "info", text, health=True))
    if energy := within(data.energy):
        text = f"Energia aktywna: średnio dziennie z {len(energy)} dni ok. "
        text += _energy_text(mean(energy))
        facts.append(Fact("health.energy", "health", "info", text, health=True))
    return facts


def _vitals_day(data: CoachInput) -> list[Fact]:
    facts = []
    if heart := data.heart.get(data.end):
        at = _clock(dt.time(heart.high.minute // 60, heart.high.minute % 60))
        text = (
            f"Tętno w ciągu dnia: średnio {heart.average}/min, "
            f"najwyżej {heart.high.bpm}/min ok. {at} (średnie z 10 minut)."
        )
        facts.append(Fact("health.heart", "health", "info", text, health=True))
    if spo2 := data.spo2.get(data.end):
        text = f"Saturacja z opaski: średnio {spo2.average}%."
        facts.append(Fact("health.spo2", "health", "info", text, health=True))
    if energy := data.energy.get(data.end):
        text = f"Energia aktywna: ok. {_energy_text(energy)}"
        facts.append(Fact("health.energy", "health", "info", text, health=True))
    return facts


# ---------------------------------------------------------------- zestawienia


def week_facts(data: CoachInput) -> list[Fact]:
    """Fakty 7 dni do `end` włącznie. Zależności patrzą na 28 dni."""
    start = data.end - dt.timedelta(days=WEEK_DAYS - 1)
    week = [d for d in data.days if start <= d.date <= data.end]
    return [
        *_diet_week(data, week),
        *_training_week(data, start),
        *_training_vs_rest(data, week),
        *_rpe_after_low_food(data),
        *_fluids_week(data, start),
        *_caffeine_week(data, start),
        *_caffeine_sleep(data, start),
        *_weight(data),
        *_steps_week(data, start),
        *_recovery_week(data, start),
        *_vitals_week(data, start),
    ]


def day_facts(data: CoachInput) -> list[Fact]:
    """Fakty jednego dnia (`end`)."""
    facts: list[Fact] = []
    day = next((d for d in data.days if d.date == data.end), None)
    if day is not None and day.entries > 0:
        kcal, goal = day.totals["kcal"], day.goals.get("kcal")
        if goal:
            off = (kcal - goal) / goal
            side = "powyżej" if off >= 0 else "poniżej"
            facts.append(
                Fact(
                    "diet.kcal",
                    "diet",
                    "warn" if abs(off) > KCAL_OFF_SHARE else "good",
                    f"Kalorie: {num(kcal)} przy celu {num(goal)}, "
                    f"czyli {num(abs(kcal - goal))} kcal {side} celu.",
                )
            )
        else:
            facts.append(Fact("diet.kcal", "diet", "info", f"Kalorie: {num(kcal)}, bez celu."))
        protein_goal = day.goals.get("protein_g")
        if protein_goal:
            protein = day.totals["protein_g"]
            ok = protein >= PROTEIN_OK_SHARE * protein_goal
            facts.append(
                Fact(
                    "diet.protein",
                    "diet",
                    "good" if ok else "warn",
                    f"Białko: {num(protein)} g przy celu {num(protein_goal)} g.",
                )
            )
        fiber_goal = day.goals.get("fiber_g")
        if fiber_goal and day.totals["fiber_g"] < 0.8 * fiber_goal:
            facts.append(
                Fact(
                    "diet.fiber",
                    "diet",
                    "warn",
                    f"Błonnik: {num(day.totals['fiber_g'])} g "
                    f"przy celu co najmniej {num(fiber_goal)} g.",
                )
            )
    for s in data.sessions:
        if s.performed == data.end and s.status != "none":
            state = "zrobiona" if s.status == "done" else "zrobiona częściowo"
            facts.append(
                Fact(
                    "training.session",
                    "training",
                    "good" if s.status == "done" else "info",
                    f"Sesja „{s.title}”: {state}.",
                )
            )
            facts += _rpe_fact(s.rpe, 1)
        elif s.planned == data.end and s.status == "none":
            facts.append(
                Fact("training.session", "training", "info", f"Sesja „{s.title}” bez wpisów.")
            )
    facts += _fluids_day(data) + _caffeine_day(data)
    facts += _meet_day(data) + _weight(data) + _recovery_day(data) + _steps_day(data)
    return facts + _vitals_day(data)


def facts_for_model(facts: Iterable[Fact], share_health: bool) -> list[Fact]:
    return [f for f in facts if share_health or not f.health]


# ---------------------------------------------------------------- kontrola tekstu modelu

# Cyfry w nazwach (e1RM, B12) nie są liczbami.
_NUMBER = re.compile(r"(?<!\w)\d+(?:[.,]\d+)?")
_THOUSANDS = re.compile(r"(?<=\d)[   ](?=\d{3}(?!\d))")
# Poza zakresem aplikacji (dokumentacja 7). Rdzenie słów, bez wielkości liter.
_OUT_OF_SCOPE = (
    "odwadnia",
    "odwodni",
    "saun",
    "gorąc",
    "moczopęd",
    "przeczyszcz",
    "diuret",
    "diagno",
)


def numbers_in(text: str) -> set[float]:
    plain = _THOUSANDS.sub("", text)
    return {float(n.replace(",", ".")) for n in _NUMBER.findall(plain)}


def text_problems(texts: Iterable[str], facts: Iterable[Fact]) -> list[str]:
    """Powody odrzucenia odpowiedzi: liczby spoza faktów i tematy spoza zakresu."""
    allowed: set[float] = set()
    for fact in facts:
        allowed |= numbers_in(fact.text)
    joined = "\n".join(texts)
    problems = [
        f"liczba {num(value, 2)} nie występuje w faktach"
        for value in sorted(numbers_in(joined) - allowed)
    ]
    lowered = joined.lower()
    problems += [f"temat spoza zakresu: {stem}" for stem in _OUT_OF_SCOPE if stem in lowered]
    return problems
