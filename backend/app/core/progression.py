"""Progresja i postęp w planie ogólnym (etap 7, 14.12.2026).

Plan ogólny (`meta.mode = "general"`) nie ma TM ani e1RM: ćwiczenie ma zakres powtórzeń
(np. „8-10") i RPE, a ciężar dobiera się z ostatniego wyniku. Ten moduł podpowiada, co zrobić
na następnym treningu (podwójna progresja), i liczy serie na partię mięśniową oraz rekordy.
Wpis dziennika ma postać jak w `app.core.season` (`kg`, `reps`, `rpe`, `done`, `ok`).
"""

import datetime as dt
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.core.season import Logs, WeekSlot, number
from app.core.text_pl import num

DEFAULT_STEP_KG = 2.5
# Partie mięśniowe: klucz w pliku planu (`muscle_group`) i nazwa na ekranie.
MUSCLE_GROUPS = {
    "chest": "Klatka",
    "back": "Plecy",
    "shoulders": "Barki",
    "biceps": "Biceps",
    "triceps": "Triceps",
    "quads": "Czworogłowe",
    "hamstrings": "Dwugłowe uda",
    "glutes": "Pośladki",
    "calves": "Łydki",
    "core": "Brzuch",
}
OTHER_GROUP = "other"
OTHER_LABEL = "Inne"
# RPE ponad plan o tyle i więcej znaczy, że ciężar był za duży.
RPE_TOLERANCE = 0.5

_RANGE = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*(?:[-–—]\s*(\d+(?:[.,]\d+)?))?\s*$")


def parse_range(value: object) -> tuple[float, float] | None:
    """Zakres z planu: „8-10", „8–10", „8", 8 albo „7,5-8"; inny zapis to brak."""
    if isinstance(value, int | float) and not isinstance(value, bool):
        n = number(value)
        return (n, n) if n is not None else None
    match = _RANGE.match(str(value or ""))
    if not match:
        return None
    lo = float(match.group(1).replace(",", "."))
    hi = float(match.group(2).replace(",", ".")) if match.group(2) else lo
    return (lo, hi) if lo <= hi else (hi, lo)


def muscle_group(exercise: Mapping, plan: Mapping | None = None) -> str | None:
    """Partia ćwiczenia: z pozycji w dniu, a gdy jej brak, z katalogu `plan.exercises`."""
    group = exercise.get("muscle_group")
    if group is None and plan:
        group = ((plan.get("exercises") or {}).get(exercise.get("name")) or {}).get("muscle_group")
    if group is None:
        return None
    return group if group in MUSCLE_GROUPS else OTHER_GROUP


def group_label(group: str | None) -> str | None:
    if group is None:
        return None
    return MUSCLE_GROUPS.get(group, OTHER_LABEL)


@dataclass(frozen=True)
class ProgressionHint:
    """Podpowiedź na następny trening.

    kind: „add" (dołóż ciężar), „reps" (dobij powtórzenia), „hold" (zostań przy ciężarze,
    bo RPE było wyższe niż w planie), „reduce" (za ciężko, zejdź z ciężaru).
    """

    kind: str
    kg: float
    reps: int
    text: str


def progression_hint(
    exercise: Mapping, last_entry: Mapping | None, step_kg: float | None = None
) -> ProgressionHint | None:
    """Podwójna progresja: najpierw powtórzenia do górnej granicy zakresu, potem ciężar.

    `last_entry` to ostatni wynik tego ćwiczenia (`kg`, `reps`, `rpe`, jak z `last_result`).
    Bez zakresu powtórzeń w planie albo bez ostatniego ciężaru i powtórzeń nie ma podpowiedzi.
    """
    reps_range = parse_range(exercise.get("reps"))
    if reps_range is None or not last_entry:
        return None
    kg, reps = number(last_entry.get("kg")), number(last_entry.get("reps"))
    if kg is None or kg <= 0 or reps is None:
        return None
    lo, hi = int(reps_range[0]), int(reps_range[1])
    rpe = number(last_entry.get("rpe"))
    rpe_range = parse_range(exercise.get("rpe"))
    too_hard = rpe is not None and rpe_range is not None and rpe >= rpe_range[1] + RPE_TOLERANCE
    step = step_kg or number(exercise.get("increment_kg")) or DEFAULT_STEP_KG
    done = int(reps)

    if done >= hi and not too_hard:
        new_kg = kg + step
        return ProgressionHint(
            "add", new_kg, lo, f"Zakres zrobiony: dołóż {num(step, 2)} kg → {num(new_kg, 2)} × {lo}"
        )
    if done >= hi:
        return ProgressionHint(
            "hold",
            kg,
            hi,
            f"{num(kg, 2)} × {hi} przy RPE {num(rpe, 1)}: zostań przy ciężarze, aż pójdzie lżej",
        )
    if done < lo and too_hard:
        new_kg = max(kg - step, 0.0)
        return ProgressionHint(
            "reduce", new_kg, lo, f"Za ciężko: zejdź do {num(new_kg, 2)} kg i zrób {lo}"
        )
    target = min(hi, max(lo, done + 1))
    return ProgressionHint("reps", kg, target, f"Dobij powtórzenia: {num(kg, 2)} × {target}")


def _is_done(entry: Mapping | None) -> bool:
    return bool(entry and (entry.get("done") or entry.get("ok")))


def _planned_sets(exercise: Mapping) -> int:
    sets = number(exercise.get("sets"))
    return max(int(sets), 1) if sets else 1


@dataclass(frozen=True)
class GroupVolume:
    group: str
    label: str
    done: int  # serie odhaczone
    planned: int  # serie w planie


@dataclass(frozen=True)
class WeekVolume:
    key: str
    n: int
    start: dt.date
    end: dt.date
    groups: tuple[GroupVolume, ...]


def weekly_volume(season: Sequence[WeekSlot], logs: Logs, plan: Mapping) -> list[WeekVolume]:
    """Serie na partię w każdym tygodniu: zaplanowane i zrobione (odhaczone ćwiczenie liczy
    wszystkie swoje serie). Ćwiczenie bez partii trafia do „Inne". Kolejność partii jak w
    `MUSCLE_GROUPS`, „Inne" na końcu."""
    order = {g: i for i, g in enumerate([*MUSCLE_GROUPS, OTHER_GROUP])}
    out = []
    for week in season:
        done: dict[str, int] = {}
        planned: dict[str, int] = {}
        for slot in week.sessions:
            entries = (logs.get(slot.key) or {}).get("entries") or {}
            for i, ex in enumerate(slot.day.get("exercises") or []):
                if ex.get("kind") == "att":
                    continue
                group = muscle_group(ex, plan) or OTHER_GROUP
                sets = _planned_sets(ex)
                planned[group] = planned.get(group, 0) + sets
                if _is_done(entries.get(i)):
                    done[group] = done.get(group, 0) + sets
        groups = tuple(
            GroupVolume(g, group_label(g) or OTHER_LABEL, done.get(g, 0), planned[g])
            for g in sorted(planned, key=lambda g: order[g])
        )
        out.append(WeekVolume(week.key, week.n, week.start, week.end, groups))
    return out


@dataclass(frozen=True)
class ExerciseRecord:
    name: str
    group: str | None
    kg: float
    reps: int | None
    date: dt.date


def exercise_records(season: Sequence[WeekSlot], logs: Logs, plan: Mapping) -> list[ExerciseRecord]:
    """Najlepszy wynik każdego ćwiczenia: największy ciężar, przy remisie więcej powtórzeń,
    przy pełnym remisie pierwszy raz. Od najświeższego rekordu."""
    best: dict[str, ExerciseRecord] = {}
    for week in season:
        for slot in week.sessions:
            entries = (logs.get(slot.key) or {}).get("entries") or {}
            for i, ex in enumerate(slot.day.get("exercises") or []):
                entry = entries.get(i)
                name = ex.get("name")
                kg = number(entry.get("kg")) if entry and name else None
                if kg is None or kg <= 0:
                    continue
                reps = number(entry.get("reps"))
                record = ExerciseRecord(
                    name, muscle_group(ex, plan), kg, int(reps) if reps else None, slot.date
                )
                old = best.get(name)
                if old is None or _better(record, old):
                    best[name] = record
    return sorted(best.values(), key=lambda r: (r.date, r.name), reverse=True)


def _better(new: ExerciseRecord, old: ExerciseRecord) -> bool:
    if new.kg != old.kg:
        return new.kg > old.kg
    if (new.reps or 0) != (old.reps or 0):
        return (new.reps or 0) > (old.reps or 0)
    return new.date < old.date
