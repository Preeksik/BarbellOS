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

from app.core.energy import TdeeEstimate, weight_trend
from app.core.profile import MAX_LOSS_SHARE_PER_WEEK
from app.core.season import LiftPoint
from app.core.training import round_to_step

Area = Literal["diet", "training", "weight", "link"]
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
WEIGHT_FRESH_DAYS = 7
WEIGHT_MIN_GAP = 10
WEIGHT_MAX_GAP = 21
WEIGHT_MIN_POINTS = 4
PACE_TOLERANCE = 0.2  # kg na tydzień
MEET_WINDOW_DAYS = 56
MEET_LAST_DAYS = 7
MEET_OVER_SHARE = 0.02  # dokumentacja 7, do potwierdzenia z trenerem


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


# ---------------------------------------------------------------- pomocnicze


def num(value: float, digits: int = 0) -> str:
    """Liczba po polsku, bez zbędnych zer i bez separatora tysięcy."""
    text = f"{round(value, digits):.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return ("0" if text == "-0" else text).replace(".", ",")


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


def performed_date(planned: dt.date, saved: dt.date | None) -> dt.date:
    """Dzień treningu: data zapisu, gdy jest blisko planu; późniejsza poprawka się nie liczy."""
    if saved is not None and abs((saved - planned).days) < WEEK_DAYS:
        return saved
    return planned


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
    trend = {d: w for d, w in weight_trend(data.weights).items() if d <= data.end}
    if not trend:
        return []
    last = max(trend)
    if (data.end - last).days > WEIGHT_FRESH_DAYS:
        return []
    now = trend[last]
    facts = []
    earlier = [d for d in trend if WEIGHT_MIN_GAP <= (last - d).days <= WEIGHT_MAX_GAP]
    if earlier:
        base = min(earlier, key=lambda d: abs((last - d).days - 14))
        points = sum(1 for d in data.weights if base <= d <= last)
        if points >= WEIGHT_MIN_POINTS:
            rate = (now - trend[base]) / (last - base).days * 7
            text = f"Trend masy ciała {num(now, 1)} kg, zmiana {_signed(rate)} kg na tydzień"
            kind: Kind = "info"
            if data.pace_kg_week is not None:
                text += f" przy celu {_signed(data.pace_kg_week)} kg"
                tolerance = max(PACE_TOLERANCE, abs(data.pace_kg_week) / 2)
                kind = "warn" if abs(rate - data.pace_kg_week) > tolerance else "good"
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
    facts += _meet(data, now)
    return facts


def _signed(value: float) -> str:
    text = num(value, 2)
    return text if text.startswith("-") or text == "0" else f"+{text}"


def _meet(data: CoachInput, trend_kg: float) -> list[Fact]:
    if data.meet is None:
        return []
    days = (data.meet.date - data.end).days
    over = trend_kg - data.meet.limit_kg
    if not 0 < days <= MEET_WINDOW_DAYS or over <= 0:
        return []
    limit = num(data.meet.limit_kg, 1)
    if days <= MEET_LAST_DAYS and over > MEET_OVER_SHARE * trend_kg:
        text = (
            f"Do startu {days} dni, trend jest {num(over, 1)} kg powyżej limitu {limit} kg. "
            "To więcej, niż obejmuje szablon tygodnia startowego: start w wyższej kategorii "
            "albo decyzja z trenerem."
        )
    else:
        rate = over / days * 7
        text = (
            f"Do startu {days} dni, trend jest {num(over, 1)} kg powyżej limitu {limit} kg: "
            f"samą dietą trzeba średnio {num(rate, 2)} kg na tydzień."
        )
        if rate > MAX_LOSS_SHARE_PER_WEEK * trend_kg:
            text += (
                f" To szybciej niż {num(MAX_LOSS_SHARE_PER_WEEK * 100)}% masy ciała na tydzień, "
                "czyli więcej, niż dopuszcza plan żywieniowy."
            )
    return [Fact("weight.meet", "weight", "warn", text, health=True)]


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
        *_weight(data),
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
    return facts + _weight(data)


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
