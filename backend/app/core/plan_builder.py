"""Gotowe plany ogólne z kwestionariusza (etap 7, krok 2, 15.12.2026), bez AI.

Wejście to odpowiedzi z kreatora (`BuilderAnswers`), wyjście to plik planu w trybie ogólnym
(format z dokumentacji 5.8, `meta.mode = "general"`, `meta.source = "preset"`), podsumowanie
do podglądu i ostrzeżenia. Wszystko deterministyczne: te same odpowiedzi dają ten sam plan.

Kolejność:
1. `compute_constraints`: dozwolone ćwiczenia (sprzęt, kontuzje), serie, powtórzenia, RPE,
   dni i czas. W kroku 3 te same ograniczenia dostanie prompt AI.
2. Wybór archetypu (FBW, Góra/Dół, Push/Pull, PPL, powerbuilding, siła SBD, siła pod inny
   sport) z liczby dni, celu, stażu i innego sportu.
3. Każdy dzień archetypu to lista miejsc („przysiad”, „wiosłowanie”…). Miejsce dostaje pierwsze
   dozwolone ćwiczenie z listy kandydatów; bez kandydata wchodzi miejsce zastępcze albo
   ostrzeżenie.
4. Serie z mnożnika (staż, cel, inny sport) i priorytetu, potem przycięcie do czasu sesji:
   najpierw serie i ćwiczenia izolowane, na końcu ruchy podstawowe.
5. Dni tygodnia z najmniejszą liczbą kolizji z innym sportem, tygodnie z rozładowaniem.

Na końcu pliku: szkic z AI (krok 3, `compile_ai_blueprint`) i plan ułożony samodzielnie
(krok 4, `compile_manual_plan` i `analyze_manual_plan`). Wszystkie trzy kończą się w `_assemble`.
"""

import datetime as dt
import itertools
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from app.core.exercise_catalog import (
    BY_KEY,
    CATALOG,
    ExerciseDef,
    equipment_allows,
    is_allowed,
)
from app.core.progression import MUSCLE_GROUPS, OTHER_GROUP, group_label, parse_range

GOALS = ("hypertrophy", "strength", "fat_loss", "general_fitness", "sport_support")
EXPERIENCE = ("beginner", "intermediate", "advanced")
SESSION_MINUTES = (30, 45, 60, 75, 90)
OTHER_SPORTS = ("none", "endurance", "combat", "team_sport", "other")
PRIORITIES = ("balanced", "upper", "lower", "back", "chest_arms", "sbd")
BLOCK_WEEKS = (4, 6, 8, 12)

GOAL_LABELS = {
    "hypertrophy": "Budowa mięśni",
    "strength": "Siła",
    "fat_loss": "Redukcja",
    "general_fitness": "Forma ogólna",
    "sport_support": "Wsparcie sportu",
}
EQUIPMENT_LABELS = {
    "full_gym": "pełna siłownia",
    "home_barbell": "domowa sztanga",
    "dumbbells_only": "hantle",
}
INJURY_LABELS = {
    "knees": "kolana",
    "low_back": "dolny odcinek pleców",
    "shoulders": "barki",
    "elbows_wrists": "łokcie i nadgarstki",
}
PRIORITY_LABELS = {
    "upper": "góra ciała",
    "lower": "nogi i pośladki",
    "back": "plecy",
    "chest_arms": "klatka i ramiona",
    "sbd": "trzy boje",
}
PRIORITY_GROUPS = {
    "balanced": frozenset(),
    "upper": frozenset({"chest", "back", "shoulders"}),
    "lower": frozenset({"quads", "hamstrings", "glutes"}),
    "back": frozenset({"back"}),
    "chest_arms": frozenset({"chest", "biceps", "triceps"}),
    "sbd": frozenset(),  # trzy boje: premia dla miejsc przysiadu, wyciskania i martwego
}
SBD_SLOTS = frozenset({"squat", "bench", "deadlift"})
PRIORITY_BONUS_SETS = 3  # najwyżej tyle serii tygodniowo więcej dla priorytetu

ROLES = ("main", "secondary", "accessory")
BASE_SETS = {"main": 3, "secondary": 3, "accessory": 3}
MIN_SETS = 2
MAX_SETS = 5
# Minuty na serię razem z przerwą; przejście między ćwiczeniami i rozgrzewka osobno.
SET_MINUTES = {"main": 3.0, "secondary": 2.5, "accessory": 2.0}
STRENGTH_MAIN_SET_MINUTES = 3.5
TRANSITION_MINUTES = 1.0
DEFAULT_WEEKDAYS = {
    2: (0, 3),
    3: (0, 2, 4),
    4: (0, 1, 3, 4),
    5: (0, 1, 2, 4, 5),
    6: (0, 1, 2, 3, 4, 5),
}
DAY_CODES = ("A", "B", "C", "D", "E", "F")

# Powtórzenia i RPE według celu: (główne, pomocnicze, akcesoria).
REPS = {
    "hypertrophy": ("6-10", "8-12", "10-15"),
    "strength": ("3-5", "5-8", "8-12"),
    "fat_loss": ("6-10", "8-12", "12-15"),
    "general_fitness": ("6-10", "8-12", "10-15"),
    "sport_support": ("4-6", "6-10", "10-15"),
}
RPE = {
    "beginner": ("6-7", "6-7", "7-8"),
    "intermediate": ("7-8", "7-8", "8-9"),
    "advanced": ("7-8", "8", "8-9"),
}
DELOAD_RPE = ("5-6", "6", "6-7")
CORE_REPS = {"plank": "30-45 s", "side_plank": "20-30 s", "farmer_carry": "30-40 m"}


@dataclass(frozen=True)
class BuilderAnswers:
    goal: str
    experience: str
    days_per_week: int
    session_minutes: int
    equipment: str
    start_date: dt.date
    weeks: int = 8
    preferred_weekdays: tuple[int, ...] | None = None
    other_sport: str = "none"
    other_sport_sessions: int = 0
    other_sport_weekdays: tuple[int, ...] | None = None
    injuries: frozenset[str] = frozenset()
    priority: str = "balanced"
    notes: str | None = None


@dataclass(frozen=True)
class Constraints:
    """Ograniczenia z odpowiedzi: pilnują gotowców, w kroku 3 trafią do promptu AI."""

    allowed_keys: frozenset[str]
    volume_multiplier: float
    sets_per_exercise: dict[str, tuple[int, int]]  # rola → (min, max)
    weekly_sets_per_group: tuple[int, int]  # rozsądny zakres serii tygodniowo na partię
    reps: dict[str, str]  # rola → zakres powtórzeń
    rpe: dict[str, str]  # rola → RPE
    days_per_week: int
    training_weekdays: tuple[int, ...] | None  # wybrane przez użytkownika
    avoid_weekdays: tuple[int, ...]  # dni innego sportu
    session_minutes: int
    priority_groups: frozenset[str]


def sport_load(answers: BuilderAnswers) -> int:
    return 0 if answers.other_sport == "none" else answers.other_sport_sessions


def compute_constraints(answers: BuilderAnswers) -> Constraints:
    multiplier = {"beginner": 0.8, "intermediate": 1.0, "advanced": 1.2}[answers.experience]
    multiplier *= {
        "hypertrophy": 1.0,
        "strength": 0.9,
        "fat_loss": 0.8,
        "general_fitness": 0.85,
        "sport_support": 0.75,
    }[answers.goal]
    sport = sport_load(answers)
    if sport >= 3:
        multiplier *= 0.8
    elif sport >= 1:
        multiplier *= 0.9
    weekly = {"beginner": (6, 12), "intermediate": (8, 16), "advanced": (10, 20)}[
        answers.experience
    ]
    if answers.goal in ("fat_loss", "sport_support") or sport >= 3:
        weekly = (max(weekly[0] - 2, 4), weekly[1] - 4)
    reps = dict(zip(ROLES, REPS[answers.goal], strict=True))
    rpe = dict(zip(ROLES, RPE[answers.experience], strict=True))
    return Constraints(
        allowed_keys=frozenset(
            e.key for e in CATALOG if is_allowed(e, answers.equipment, answers.injuries)
        ),
        volume_multiplier=round(multiplier, 3),
        sets_per_exercise={role: (MIN_SETS, MAX_SETS) for role in ROLES},
        weekly_sets_per_group=weekly,
        reps=reps,
        rpe=rpe,
        days_per_week=answers.days_per_week,
        training_weekdays=_clean_days(answers.preferred_weekdays),
        avoid_weekdays=_clean_days(answers.other_sport_weekdays) or () if sport else (),
        session_minutes=answers.session_minutes,
        priority_groups=PRIORITY_GROUPS[answers.priority],
    )


def _clean_days(days: Sequence[int] | None) -> tuple[int, ...] | None:
    if not days:
        return None
    return tuple(sorted({int(d) for d in days if 0 <= int(d) <= 6})) or None


# ---------------------------------------------------------------- miejsca i archetypy

# Kandydaci na miejsce w dniu, w kolejności preferencji. Wariant (drugi dzień FBW itp.)
# bierze kolejnego dozwolonego kandydata.
SLOTS: dict[str, tuple[str, ...]] = {
    "squat": (
        "barbell_back_squat",
        "hack_squat",
        "leg_press",
        "front_squat",
        "smith_squat",
        "goblet_squat",
        "box_squat",
    ),
    "deadlift": (
        "deadlift",
        "trap_bar_deadlift",
        "romanian_deadlift",
        "db_romanian_deadlift",
        "db_single_leg_rdl",
    ),
    "rdl": ("romanian_deadlift", "db_romanian_deadlift", "good_morning", "db_single_leg_rdl"),
    "glute": ("hip_thrust", "db_hip_thrust", "cable_pull_through", "glute_bridge"),
    "lunge": ("bulgarian_split_squat", "db_reverse_lunge", "db_step_up", "barbell_lunge"),
    "leg_curl": ("lying_leg_curl", "seated_leg_curl", "nordic_curl", "db_single_leg_rdl"),
    "quad_iso": ("leg_extension", "db_step_up", "goblet_squat"),
    "calves": ("standing_calf_raise", "seated_calf_raise", "db_calf_raise"),
    "bench": ("bench_press", "db_bench_press", "machine_chest_press", "db_floor_press", "push_up"),
    "incline": (
        "incline_bench_press",
        "db_incline_press",
        "machine_chest_press",
        "db_floor_press",
        "push_up",
    ),
    "chest_iso": ("pec_deck", "cable_fly", "db_fly", "push_up"),
    "ohp": ("overhead_press", "db_shoulder_press", "machine_shoulder_press", "landmine_press"),
    "lateral": ("db_lateral_raise", "cable_lateral_raise"),
    "rear_delt": ("face_pull", "reverse_pec_deck", "rear_delt_fly"),
    "row": (
        "barbell_row",
        "seated_cable_row",
        "chest_supported_row",
        "db_row",
        "machine_row",
        "inverted_row",
    ),
    "vpull": (
        "lat_pulldown",
        "pull_up",
        "chin_up",
        "neutral_pulldown",
        "assisted_pull_up",
        "db_pullover",
    ),
    "biceps": (
        "db_curl",
        "barbell_curl",
        "hammer_curl",
        "cable_curl",
        "incline_db_curl",
        "preacher_curl",
    ),
    "triceps": (
        "triceps_pushdown",
        "skull_crusher",
        "overhead_cable_extension",
        "db_kickback",
        "db_overhead_extension",
        "close_grip_push_up",
    ),
    "close_grip": ("close_grip_bench", "close_grip_push_up", "db_floor_press", "triceps_pushdown"),
    "core": (
        "plank",
        "dead_bug",
        "cable_crunch",
        "pallof_press",
        "hanging_knee_raise",
        "side_plank",
        "farmer_carry",
    ),
}
# Gdy żaden kandydat nie pasuje (sprzęt, kontuzje): miejsca zastępcze po kolei.
FALLBACK: dict[str, tuple[str, ...]] = {
    "squat": ("lunge", "glute"),
    "lunge": ("glute", "leg_curl"),
    "quad_iso": ("lunge", "glute"),
    "deadlift": ("glute", "rdl", "leg_curl"),
    "rdl": ("glute", "leg_curl"),
    "leg_curl": ("glute",),
    "bench": ("chest_iso",),
    "incline": ("bench", "chest_iso"),
    "chest_iso": ("bench",),
    "ohp": ("lateral",),
    "vpull": ("row",),
    "row": ("vpull",),
    "close_grip": ("triceps",),
    "triceps": ("close_grip",),
}
HEAVY_LEG_SLOTS = frozenset({"squat", "deadlift"})


@dataclass(frozen=True)
class SlotSpec:
    slot: str
    role: str
    variant: int = 0


def _s(slot: str, role: str = "accessory", variant: int = 0) -> SlotSpec:
    return SlotSpec(slot, role, variant)


@dataclass(frozen=True)
class DayTemplate:
    title: str
    slots: tuple[SlotSpec, ...]

    @property
    def heavy_legs(self) -> bool:
        return any(s.slot in HEAVY_LEG_SLOTS and s.role == "main" for s in self.slots)


@dataclass(frozen=True)
class Archetype:
    key: str
    label: str
    why: str
    days: tuple[DayTemplate, ...]


def _day(title: str, *slots: SlotSpec) -> DayTemplate:
    return DayTemplate(title, slots)


FBW_A = _day(
    "Całe ciało A",
    _s("squat", "main"),
    _s("bench", "main"),
    _s("row", "main"),
    _s("rdl", "secondary"),
    _s("lateral"),
    _s("biceps"),
    _s("core"),
)
FBW_B = _day(
    "Całe ciało B",
    _s("deadlift", "main"),
    _s("ohp", "main"),
    _s("vpull", "main"),
    _s("lunge", "secondary"),
    _s("incline", "secondary", 1),
    _s("triceps"),
    _s("calves"),
)
FBW_C = _day(
    "Całe ciało C",
    _s("squat", "main", 1),
    _s("incline", "main"),
    _s("row", "main", 1),
    _s("glute", "secondary"),
    _s("rear_delt"),
    _s("biceps", "accessory", 1),
    _s("core", "accessory", 1),
)
UPPER_1 = _day(
    "Góra 1",
    _s("bench", "main"),
    _s("row", "main"),
    _s("ohp", "secondary"),
    _s("vpull", "secondary"),
    _s("lateral"),
    _s("biceps"),
    _s("triceps"),
)
LOWER_1 = _day(
    "Dół 1",
    _s("squat", "main"),
    _s("rdl", "secondary"),
    _s("lunge", "secondary"),
    _s("leg_curl"),
    _s("calves"),
    _s("core"),
)
UPPER_2 = _day(
    "Góra 2",
    _s("incline", "main"),
    _s("vpull", "main", 1),
    _s("row", "secondary", 1),
    _s("chest_iso"),
    _s("rear_delt"),
    _s("biceps", "accessory", 1),
    _s("triceps", "accessory", 1),
)
LOWER_2 = _day(
    "Dół 2",
    _s("deadlift", "main"),
    _s("squat", "secondary", 1),
    _s("glute", "secondary"),
    _s("quad_iso"),
    _s("calves", "accessory", 1),
    _s("core", "accessory", 1),
)
PUSH_A = _day(
    "Push A",
    _s("bench", "main"),
    _s("squat", "main"),
    _s("ohp", "secondary"),
    _s("quad_iso"),
    _s("lateral"),
    _s("triceps"),
)
PULL_A = _day(
    "Pull A",
    _s("deadlift", "main"),
    _s("vpull", "main"),
    _s("row", "secondary"),
    _s("leg_curl"),
    _s("rear_delt"),
    _s("biceps"),
)
PUSH_B = _day(
    "Push B",
    _s("incline", "main"),
    _s("lunge", "main"),
    _s("ohp", "secondary", 1),
    _s("chest_iso"),
    _s("triceps", "accessory", 1),
    _s("calves"),
)
PULL_B = _day(
    "Pull B",
    _s("row", "main", 1),
    _s("rdl", "main"),
    _s("vpull", "secondary", 1),
    _s("glute"),
    _s("biceps", "accessory", 1),
    _s("core"),
)
PPL_PUSH = _day(
    "Push",
    _s("bench", "main"),
    _s("ohp", "secondary"),
    _s("incline", "secondary", 1),
    _s("lateral"),
    _s("chest_iso"),
    _s("triceps"),
)
PPL_PULL = _day(
    "Pull",
    _s("row", "main"),
    _s("vpull", "main"),
    _s("row", "secondary", 1),
    _s("rear_delt"),
    _s("biceps"),
    _s("biceps", "accessory", 1),
)
PPL_LEGS = _day(
    "Nogi",
    _s("squat", "main"),
    _s("rdl", "secondary"),
    _s("lunge", "secondary"),
    _s("leg_curl"),
    _s("calves"),
    _s("core"),
)
PPL_PUSH_B = replace(
    PPL_PUSH,
    title="Push B",
    slots=(
        _s("incline", "main"),
        _s("ohp", "secondary", 1),
        _s("bench", "secondary", 1),
        _s("lateral", "accessory", 1),
        _s("triceps", "accessory", 1),
        _s("chest_iso", "accessory", 1),
    ),
)
PPL_PULL_B = replace(
    PPL_PULL,
    title="Pull B",
    slots=(
        _s("vpull", "main", 1),
        _s("row", "main", 1),
        _s("deadlift", "secondary", 2),
        _s("rear_delt", "accessory", 1),
        _s("biceps", "accessory", 2),
        _s("core", "accessory", 1),
    ),
)
PPL_LEGS_B = replace(
    PPL_LEGS,
    title="Nogi B",
    slots=(
        _s("deadlift", "main"),
        _s("squat", "secondary", 1),
        _s("glute", "secondary"),
        _s("quad_iso"),
        _s("calves", "accessory", 1),
        _s("core", "accessory", 1),
    ),
)
SQUAT_DAY = _day(
    "Przysiad",
    _s("squat", "main"),
    _s("bench", "secondary", 1),
    _s("lunge", "secondary"),
    _s("leg_curl"),
    _s("core"),
)
BENCH_DAY = _day(
    "Wyciskanie",
    _s("bench", "main"),
    _s("row", "main"),
    _s("ohp", "secondary"),
    _s("vpull"),
    _s("triceps"),
)
DEADLIFT_DAY = _day(
    "Martwy ciąg",
    _s("deadlift", "main"),
    _s("squat", "secondary", 1),
    _s("row", "secondary", 1),
    _s("glute"),
    _s("core", "accessory", 1),
)
BENCH_VOLUME = _day(
    "Wyciskanie objętościowe",
    _s("vpull", "main"),
    _s("bench", "secondary"),
    _s("close_grip", "secondary"),
    _s("lateral"),
    _s("biceps"),
    _s("rear_delt"),
)
SBD_1 = _day(
    "Przysiad i wyciskanie",
    _s("squat", "main"),
    _s("bench", "main"),
    _s("row", "secondary"),
    _s("leg_curl"),
    _s("core"),
)
SBD_2 = _day(
    "Martwy i wyciskanie nad głowę",
    _s("deadlift", "main"),
    _s("ohp", "main"),
    _s("vpull", "secondary"),
    _s("lunge"),
    _s("triceps"),
)
SBD_3 = _day(
    "Wyciskanie i przysiad lżej",
    _s("bench", "main", 1),
    _s("squat", "secondary", 1),
    _s("row", "secondary", 1),
    _s("glute"),
    _s("biceps"),
)
SPORT_1 = _day(
    "Siła 1",
    _s("squat", "main"),
    _s("bench", "main"),
    _s("row", "secondary"),
    _s("core"),
)
SPORT_2 = _day(
    "Siła 2",
    _s("deadlift", "main"),
    _s("vpull", "main"),
    _s("lunge", "secondary"),
    _s("core", "accessory", 1),
)
SPORT_3 = _day(
    "Siła 3",
    _s("lunge", "main"),
    _s("ohp", "main"),
    _s("rdl", "secondary"),
    _s("rear_delt"),
)

ARCHETYPES: dict[str, Archetype] = {
    a.key: a
    for a in (
        Archetype(
            "fbw2",
            "FBW 2×",
            "Dwa treningi całego ciała: każda partia pracuje dwa razy w tygodniu.",
            (FBW_A, FBW_B),
        ),
        Archetype(
            "fbw3",
            "FBW 3×",
            "Trzy treningi całego ciała: częsta praktyka głównych ruchów i dużo czasu na "
            "regenerację.",
            (FBW_A, FBW_B, FBW_C),
        ),
        Archetype(
            "upper_lower4",
            "Góra / Dół 4×",
            "Góra i dół ciała na zmianę: każda partia dwa razy w tygodniu, krótsze sesje.",
            (UPPER_1, LOWER_1, UPPER_2, LOWER_2),
        ),
        Archetype(
            "push_pull4",
            "Push / Pull 4×",
            "Pchanie z nogami z przodu ciała i przyciąganie z tylną taśmą: dla zaawansowanych.",
            (PUSH_A, PULL_A, PUSH_B, PULL_B),
        ),
        Archetype(
            "ppl5",
            "PPL + Góra / Dół 5×",
            "Push, pull, nogi, potem góra i dół: duża objętość rozłożona na pięć dni.",
            (PPL_PUSH, PPL_PULL, PPL_LEGS, UPPER_2, LOWER_2),
        ),
        Archetype(
            "ppl6",
            "PPL 6×",
            "Push, pull, nogi dwa razy w tygodniu: najwięcej objętości przy krótkich sesjach.",
            (PPL_PUSH, PPL_PULL, PPL_LEGS, PPL_PUSH_B, PPL_PULL_B, PPL_LEGS_B),
        ),
        Archetype(
            "powerbuilding4",
            "Powerbuilding 4×",
            "Trzy boje w ciężkich seriach i akcesoria pod sylwetkę.",
            (SQUAT_DAY, BENCH_DAY, DEADLIFT_DAY, BENCH_VOLUME),
        ),
        Archetype(
            "sbd3",
            "Siła SBD 3×",
            "Przysiad, wyciskanie i martwy ciąg kilka razy w tygodniu w niskich powtórzeniach.",
            (SBD_1, SBD_2, SBD_3),
        ),
        Archetype(
            "sbd4",
            "Siła SBD 4×",
            "Osobny dzień na każdy bój i dodatkowe wyciskanie: klasyczny układ siłowy.",
            (SQUAT_DAY, BENCH_DAY, DEADLIFT_DAY, BENCH_VOLUME),
        ),
        Archetype(
            "sport2",
            "Siła pod inny sport 2×",
            "Krótkie sesje głównych ruchów: siła bez zabierania energii innemu sportowi.",
            (SPORT_1, SPORT_2),
        ),
        Archetype(
            "sport3",
            "Siła pod inny sport 3×",
            "Trzy krótkie sesje siłowe: siła i odporność na urazy obok innego sportu.",
            (SPORT_1, SPORT_2, SPORT_3),
        ),
    )
}


def choose_archetype(answers: BuilderAnswers) -> tuple[Archetype, list[str]]:
    """Archetyp z dni, celu, stażu, priorytetu i innego sportu; plus uwagi do podsumowania."""
    days, goal, notes = answers.days_per_week, answers.goal, []
    sporty = goal == "sport_support" or sport_load(answers) >= 3
    if sporty and days <= 3:
        key = f"sport{days}"
        if goal != "sport_support":
            notes.append("Przy częstym innym sporcie wybrano krótkie sesje siłowe.")
    elif goal == "strength" or answers.priority == "sbd":
        key = {2: "fbw2", 3: "sbd3", 5: "ppl5", 6: "ppl6"}.get(days) or (
            "sbd4" if goal == "strength" else "powerbuilding4"
        )
    elif days == 4 and answers.experience == "advanced" and goal == "hypertrophy":
        key = "push_pull4"
    else:
        key = {2: "fbw2", 3: "fbw3", 4: "upper_lower4", 5: "ppl5", 6: "ppl6"}[days]
    return ARCHETYPES[key], notes


# ---------------------------------------------------------------- budowa dni


@dataclass
class Item:
    exercise: ExerciseDef
    slot: str
    role: str
    sets: int
    priority: bool = False

    def minutes(self, goal: str) -> float:
        per_set = SET_MINUTES[self.role]
        if self.role == "main" and goal == "strength":
            per_set = STRENGTH_MAIN_SET_MINUTES
        return self.sets * per_set + TRANSITION_MINUTES


@dataclass
class Report:
    adaptations: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    excluded_by_injury: dict[str, set[str]] = field(default_factory=dict)  # kontuzja → nazwy
    fallbacks: list[str] = field(default_factory=list)

    def note(self, text: str) -> None:
        if text not in self.adaptations:
            self.adaptations.append(text)

    def warn(self, text: str) -> None:
        if text not in self.warnings:
            self.warnings.append(text)


def _candidates(slot: str, allowed: frozenset[str]) -> list[ExerciseDef]:
    return [BY_KEY[k] for k in SLOTS[slot] if k in allowed]


def _pick(
    spec: SlotSpec, allowed: frozenset[str], used: set[str], answers: BuilderAnswers, report: Report
) -> tuple[ExerciseDef, str] | None:
    """Ćwiczenie dla miejsca: wariant spośród dozwolonych, bez powtórki w tym samym dniu."""
    for slot in (spec.slot, *FALLBACK.get(spec.slot, ())):
        options = [e for e in _candidates(slot, allowed) if e.key not in used]
        if not options:
            continue
        chosen = options[spec.variant % len(options)]
        if slot != spec.slot:
            report.fallbacks.append(spec.slot)
        # Co wypadło przez kontuzje: pierwszy kandydat bez ograniczeń kontuzji.
        for key in SLOTS[spec.slot]:
            ex = BY_KEY[key]
            if is_allowed(ex, answers.equipment, frozenset()):
                for injury in ex.avoid_injuries & answers.injuries:
                    if ex.key != chosen.key:
                        report.excluded_by_injury.setdefault(injury, set()).add(ex.name)
                break
        return chosen, slot
    report.warn(
        f"Brak ćwiczenia na miejsce „{SLOT_LABELS[spec.slot]}” przy wybranym sprzęcie i "
        "ograniczeniach: pominięte."
    )
    return None


SLOT_LABELS = {
    "squat": "przysiad",
    "deadlift": "martwy ciąg",
    "rdl": "zawias biodrowy",
    "glute": "pośladki",
    "lunge": "wykroki",
    "leg_curl": "uginanie nóg",
    "quad_iso": "czworogłowe",
    "calves": "łydki",
    "bench": "wyciskanie",
    "incline": "wyciskanie skośne",
    "chest_iso": "rozpiętki",
    "ohp": "wyciskanie nad głowę",
    "lateral": "barki bokiem",
    "rear_delt": "tył barków",
    "row": "wiosłowanie",
    "vpull": "przyciąganie pionowe",
    "biceps": "biceps",
    "triceps": "triceps",
    "close_grip": "wyciskanie wąsko",
    "core": "brzuch",
}


def _sets(role: str, constraints: Constraints, goal: str) -> int:
    base = BASE_SETS[role] + (1 if goal == "strength" and role == "main" else 0)
    return max(MIN_SETS, min(MAX_SETS, round(base * constraints.volume_multiplier)))


def day_minutes(items: Sequence[Item], goal: str, session_minutes: int) -> float:
    warmup = 5.0 if session_minutes <= 45 else 8.0
    return warmup + sum(i.minutes(goal) for i in items)


def _fit(items: list[Item], goal: str, budget: int) -> bool:
    """Przycina dzień do czasu sesji; zwraca True, gdy trzeba było ruszyć ruchy podstawowe."""

    def over() -> bool:
        return day_minutes(items, goal, budget) > budget

    def lower(role: str, skip_priority: bool) -> None:
        for item in reversed(items):
            if not over():
                return
            if item.role == role and item.sets > MIN_SETS and not (skip_priority and item.priority):
                item.sets = MIN_SETS

    def drop(role: str, keep: int = 0, skip_priority: bool = False) -> None:
        order = sorted(
            (i for i in items if i.role == role and not (skip_priority and i.priority)),
            key=lambda i: (i.priority, -items.index(i)),
        )
        for item in order:
            if not over() or sum(i.role == role for i in items) <= keep:
                return
            items.remove(item)

    # Akcesoria spoza priorytetu: mniej serii, potem wypadają. Priorytetowe najpierw tracą
    # serie, a wypadają dopiero, gdy to nie wystarczy.
    lower("accessory", skip_priority=True)
    drop("accessory", skip_priority=True)
    lower("accessory", skip_priority=False)
    drop("accessory")
    lower("secondary", skip_priority=False)
    drop("secondary")
    touched = over()
    lower("main", skip_priority=False)
    drop("main", keep=2)
    return touched


# ---------------------------------------------------------------- dni tygodnia


def _schedule(
    archetype: Archetype, answers: BuilderAnswers, constraints: Constraints, report: Report
) -> list[tuple[int, DayTemplate]]:
    """Dzień tygodnia dla każdego dnia planu: najmniej kolizji z innym sportem.

    Kara: trening w dzień innego sportu 5, ciężkie nogi dzień przed nim 3, trzy dni treningu
    z rzędu 2, każdy dzień inny niż w domyślnym układzie 0,1. Kolejność dni planu zostaje,
    może się tylko przesunąć cyklicznie.
    """
    n = answers.days_per_week
    sport = set(constraints.avoid_weekdays)
    start = answers.start_date.weekday()

    def from_start(days: Sequence[int]) -> tuple[int, ...]:
        # Dni w kolejności od daty startu: pierwszy trening po starcie dostaje pierwszy dzień
        # planu (przy remisie kar wygrywa przesunięcie 0), więc kody A, B… zgadzają się z tytułami.
        return tuple(sorted(days, key=lambda d: (d - start) % 7))

    chosen = constraints.training_weekdays
    if chosen is not None and len(chosen) != n:
        report.warn(
            f"Wybrano {len(chosen)} dni tygodnia przy {n} treningach: dni ułożono automatycznie."
        )
        chosen = None
    pools = (
        [from_start(chosen)]
        if chosen
        else [from_start(c) for c in itertools.combinations(range(7), n)]
    )
    default = set(DEFAULT_WEEKDAYS[n])
    best: tuple[float, tuple[int, ...], int] | None = None
    for days in pools:
        for shift in range(n):
            order = archetype.days[shift:] + archetype.days[:shift]
            score = sum(5 for d in days if d in sport)
            score += sum(
                3 for d, t in zip(days, order, strict=True) if t.heavy_legs and (d + 1) % 7 in sport
            )
            run = set(days)
            score += sum(2 for d in days if (d + 1) % 7 in run and (d + 2) % 7 in run)
            score += 0.1 * len(set(days) - default) + 0.01 * shift
            if best is None or (score, days, shift) < best:
                best = (score, days, shift)
    assert best is not None
    _, days, shift = best
    order = archetype.days[shift:] + archetype.days[:shift]
    if sport:
        clashes = [d for d in days if d in sport]
        legs = [
            d for d, t in zip(days, order, strict=True) if t.heavy_legs and (d + 1) % 7 in sport
        ]
        if not clashes and not legs:
            report.note(
                "Dni treningu ułożone tak, żeby nie wypadały w dni innego sportu ani ciężkie nogi "
                "dzień przed nim."
            )
        if clashes:
            report.warn(
                "Część treningów wypada w dni innego sportu: zrób wtedy siłownię przed drugim "
                "treningiem albo kilka godzin od niego."
            )
        if legs:
            report.warn(
                "Ciężki dzień nóg wypada dzień przed innym sportem: nie dało się tego uniknąć przy "
                "tych dniach."
            )
    return list(zip(days, order, strict=True))


# ---------------------------------------------------------------- plan


@dataclass(frozen=True)
class WeeklySets:
    group: str
    label: str
    sets: int


@dataclass(frozen=True)
class BuildSummary:
    name: str
    split_label: str
    weeks: int
    sessions_per_week: int
    est_minutes: int
    weekly_sets: tuple[WeeklySets, ...]
    adaptations: tuple[str, ...]


@dataclass(frozen=True)
class BuildResult:
    plan: dict
    summary: BuildSummary
    warnings: tuple[str, ...]
    day_minutes: tuple[int, ...]  # szacunek czasu każdego dnia bazowego tygodnia
    rationale: str | None = None  # plan z AI: uzasadnienie modelu (oczyszczone)


def _reps_for(ex: ExerciseDef, role: str, constraints: Constraints) -> str:
    if ex.key in CORE_REPS:
        return CORE_REPS[ex.key]
    if ex.pattern == "core":
        return "10-15"
    # Ćwiczenie izolowane nie dostaje ciężkich zakresów nawet jako „główne”.
    if not ex.is_compound and role == "main":
        role = "secondary"
    return constraints.reps[role]


def _deload_weeks(weeks: int) -> set[int]:
    """Rozładowanie na końcu bloków planów 8- i 12-tygodniowych (12 = dwa bloki po 6)."""
    return {8: {8}, 12: {6, 12}}.get(weeks, set())


def build_preset(answers: BuilderAnswers) -> BuildResult:
    report = Report()
    constraints = compute_constraints(answers)
    archetype, notes = choose_archetype(answers)
    for text in notes:
        report.note(text)

    # 1. Ćwiczenia i serie bazowego tygodnia.
    days: list[list[Item]] = []
    for template in archetype.days:
        used: set[str] = set()
        items = []
        for spec in template.slots:
            picked = _pick(spec, constraints.allowed_keys, used, answers, report)
            if picked is None:
                continue
            ex, _ = picked
            used.add(ex.key)
            items.append(
                Item(ex, spec.slot, spec.role, _sets(spec.role, constraints, answers.goal))
            )
        days.append(items)

    # 2. Priorytet: +1 seria dla pierwszych ćwiczeń priorytetowej partii, najwyżej +3 tygodniowo.
    if answers.priority != "balanced":
        bonus = 0
        for items in days:
            for item in items:
                hit = (
                    item.slot in SBD_SLOTS and item.role == "main"
                    if answers.priority == "sbd"
                    else item.exercise.muscle_group in constraints.priority_groups
                )
                if hit:
                    item.priority = True
                    if bonus < PRIORITY_BONUS_SETS and item.sets < MAX_SETS:
                        item.sets += 1
                        bonus += 1
        if bonus:
            report.note(
                f"Priorytet: {PRIORITY_LABELS[answers.priority]} (+{bonus} serie tygodniowo)."
            )

    # 3. Czas sesji.
    trimmed_main = False
    trimmed = False
    for items in days:
        before = sum(i.sets for i in items), len(items)
        trimmed_main |= _fit(items, answers.goal, answers.session_minutes)
        trimmed |= (sum(i.sets for i in items), len(items)) != before
    if trimmed:
        report.note(
            f"Sesje skrócone do ok. {answers.session_minutes} min: mniej ćwiczeń izolowanych i "
            "serii, ruchy podstawowe zostają."
        )
    if trimmed_main:
        report.warn(
            f"{answers.session_minutes} min to mało na ten układ: ruchy podstawowe mają po 2 serie "
            "albo część z nich wypadła."
        )

    # 4. Uwagi o dopasowaniu.
    multiplier = constraints.volume_multiplier
    if answers.goal == "fat_loss":
        report.note(
            "Objętość niższa o ok. 20% ze względu na redukcję: siła zostaje, regeneracja jest "
            "słabsza."
        )
    if sport_load(answers) >= 3:
        report.note(
            f"Objętość niższa o ok. 20%: {answers.other_sport_sessions} treningi innego sportu w "
            "tygodniu."
        )
    elif sport_load(answers) >= 1:
        report.note("Objętość nieco niższa ze względu na inny sport.")
    if answers.experience == "beginner":
        report.note("Staż początkujący: mniej serii i RPE 6–7, czyli zapas kilku powtórzeń.")
    elif answers.experience == "advanced" and multiplier >= 1:
        report.note("Staż zaawansowany: więcej serii na ćwiczenie.")
    if answers.equipment != "full_gym":
        report.note(f"Ćwiczenia dobrane do sprzętu: {EQUIPMENT_LABELS[answers.equipment]}.")
    for injury in sorted(report.excluded_by_injury):
        names = sorted(report.excluded_by_injury[injury])
        report.note(
            f"Bez obciążania: {INJURY_LABELS[injury]}. Zamiast m.in. „{names[0]}” są zamienniki."
        )
    for injury in sorted(answers.injuries):
        if injury not in report.excluded_by_injury:
            report.note(
                f"Bez obciążania: {INJURY_LABELS[injury]} (plan i tak nie miał takich ćwiczeń)."
            )
    for slot in sorted(set(report.fallbacks)):
        report.warn(
            f"Brak zamiennika „{SLOT_LABELS[slot]}” przy tym sprzęcie i ograniczeniach: w to "
            "miejsce weszło inne ćwiczenie."
        )
    if answers.experience == "beginner" and answers.days_per_week >= 5:
        report.warn("Na początek wystarczą 3–4 treningi w tygodniu: przy 5–6 łatwo o przemęczenie.")
    if answers.notes and answers.notes.strip():
        report.warn(
            "Gotowy plan nie czyta uwag z pola tekstowego. Żeby je uwzględnić, użyj opcji „Ułóż z "
            "AI”."
        )

    # 5. Dni tygodnia i tygodnie.
    schedule = _schedule(archetype, answers, constraints, report)
    index = {id(t): i for i, t in enumerate(archetype.days)}
    return _assemble(
        days,
        [t.title for t in archetype.days],
        [(weekday, index[id(template)]) for weekday, template in schedule],
        answers,
        constraints,
        report,
        name=f"{archetype.label} · {GOAL_LABELS[answers.goal]}",
        split_label=archetype.label,
        source="preset",
        archetype=archetype.key,
        rules=lambda r: _rules(archetype, answers, r),
    )


def _assemble(
    days: list[list[Item]],
    titles: list[str],
    schedule: list[tuple[int, int]],
    answers: BuilderAnswers,
    constraints: Constraints,
    report: Report,
    *,
    name: str,
    split_label: str,
    source: str,
    archetype: str,
    rules: Callable[[Report], list[dict]],
) -> BuildResult:
    """Tydzień bazowy (ćwiczenia dni i ich dni tygodnia) -> plik planu ogólnego i podsumowanie.

    Wspólne dla gotowych planów, planów z AI i planów ułożonych samodzielnie. `schedule` to
    pary (dzień tygodnia 0–6, indeks dnia w `days`); kolejność i kody A, B… wynikają
    z odległości od daty startu.
    """
    deloads = _deload_weeks(answers.weeks)
    blocks = {"b1": {"name": "Blok 1", "focus": _focus(answers.goal)}}
    if answers.weeks == 12:
        blocks["b2"] = {"name": "Blok 2", "focus": _focus(answers.goal)}
    if deloads:
        blocks["deload"] = {
            "name": "Rozładowanie",
            "focus": "Mniej serii i niższe RPE, ciężary jak w poprzednim tygodniu.",
        }
        report.note(
            "Tydzień rozładowania na końcu "
            + ("każdego bloku (6. i 12.)." if len(deloads) > 1 else f"bloku ({answers.weeks}.).")
        )

    # season.py liczy datę jako start_date + day_offset: przesunięcie od dnia startu, nie numer
    # dnia tygodnia. Dni po kolei od startu, więc w 1. tygodniu nic nie wypada przed startem.
    start_weekday = answers.start_date.weekday()
    offsets = sorted(
        (((weekday - start_weekday) % 7, i) for weekday, i in schedule), key=lambda pair: pair[0]
    )
    weeks = []
    for n in range(1, answers.weeks + 1):
        deload = n in deloads
        block = "deload" if deload else ("b2" if answers.weeks == 12 and n > 6 else "b1")
        week_days = []
        for position, (offset, i) in enumerate(offsets):
            items = days[i]
            timed = [replace(x, sets=_deload_sets(x.sets)) for x in items] if deload else items
            week_days.append(
                {
                    "code": DAY_CODES[position],
                    "title": titles[i],
                    # Szacunek z serii tego tygodnia (nagłówek sesji, cel płynów), nie budżet.
                    "minutes": round(day_minutes(timed, answers.goal, answers.session_minutes)),
                    "day_offset": offset,
                    "exercises": [_item(x, constraints, deload) for x in items],
                }
            )
        week = {"id": f"p{n:02d}", "block": block, "days": week_days}
        if deload:
            week["note"] = "Tydzień lżejszy: mniej serii, RPE niżej, ciężar jak tydzień wcześniej."
        weeks.append(week)

    used = {i.exercise for items in days for i in items}
    plan = {
        "meta": {
            "name": name,
            "mode": "general",
            "source": source,
            "archetype": archetype,
            "start_date": answers.start_date.isoformat(),
        },
        "blocks": blocks,
        "exercises": {
            # Własne ćwiczenie (plan ułożony samodzielnie) nie ma klucza katalogu ani wskazówki.
            e.name: {"key": e.key or None, "muscle_group": e.muscle_group, "cue": e.cue or None}
            for e in sorted(used, key=lambda e: e.name)
        },
        "notes": {"rules": rules(report)},
        "weeks": weeks,
    }

    totals: dict[str, int] = {}
    for items in days:
        for i in items:
            totals[i.exercise.muscle_group] = totals.get(i.exercise.muscle_group, 0) + i.sets
    minutes = tuple(
        round(day_minutes(items, answers.goal, answers.session_minutes)) for items in days
    )
    summary = BuildSummary(
        name=name,
        split_label=split_label,
        weeks=answers.weeks,
        sessions_per_week=answers.days_per_week,
        est_minutes=max(minutes),
        weekly_sets=tuple(
            WeeklySets(g, group_label(g) or "", totals[g])
            for g in (*MUSCLE_GROUPS, OTHER_GROUP)
            if totals.get(g)
        ),
        adaptations=tuple(report.adaptations),
    )
    return BuildResult(plan, summary, tuple(report.warnings), minutes)


def _deload_sets(sets: int) -> int:
    return max(1, round(sets * 0.6))


def _item(item: Item, constraints: Constraints, deload: bool) -> dict:
    role_index = ROLES.index(item.role)
    sets = _deload_sets(item.sets) if deload else item.sets
    out = {
        "name": item.exercise.name,
        "kind": "acc",
        "tier": {"main": "main", "secondary": "var", "accessory": "acc"}[item.role],
        "lift": None,
        "sets": sets,
        "reps": getattr(item, "reps", None) or _reps_for(item.exercise, item.role, constraints),
        "muscle_group": item.exercise.muscle_group,
        "increment_kg": item.exercise.increment_kg,
    }
    if isinstance(item, ManualItem):
        # Własny plan: krok ciężaru i RPE od użytkownika; bez RPE nie ma go też w rozładowaniu.
        out["increment_kg"] = item.increment_kg
        if item.rpe:
            out["rpe"] = DELOAD_RPE[role_index] if deload else item.rpe
    elif item.exercise.pattern != "core":
        out["rpe"] = DELOAD_RPE[role_index] if deload else constraints.rpe[item.role]
    if note := getattr(item, "note", None):
        out["note"] = note  # karta ćwiczenia pokazuje ją zamiast wskazówki z katalogu
    return out


def _focus(goal: str) -> str:
    return {
        "hypertrophy": "Objętość w zakresach 6–15 powtórzeń, podwójna progresja.",
        "strength": "Główne ruchy w niskich powtórzeniach, akcesoria pod słabe punkty.",
        "fat_loss": "Utrzymanie siły i mięśni przy deficycie: mniej serii, bez treningu do upadku.",
        "general_fitness": "Siła i sprawność na co dzień, umiarkowana objętość.",
        "sport_support": "Siła i odporność na urazy przy jak najmniejszym zmęczeniu.",
    }[goal]


def _p(text: str) -> dict:
    return {"type": "p", "text": text}


def _list(*items: str) -> dict:
    return {"type": "list", "items": [{"text": t} for t in items]}


def _rules(archetype: Archetype, answers: BuilderAnswers, report: Report) -> list[dict]:
    why = [
        _p(
            f"{archetype.label}: {archetype.why} Cel: {GOAL_LABELS[answers.goal].lower()}, "
            f"{answers.days_per_week} treningi w tygodniu po ok. {answers.session_minutes} min."
        )
    ]
    if report.adaptations:
        why.append(_list(*report.adaptations))
    return [
        {"title": "Dlaczego taki plan", "blocks": why},
        _progression_rules(),
        *_common_rules(),
    ]


def _progression_rules(extra: str | None = None) -> dict:
    return {
        "title": "Podwójna progresja",
        "blocks": [
            *([_p(extra)] if extra else []),
            _p(
                "Każde ćwiczenie ma zakres powtórzeń, np. 8-10. Zacznij od ciężaru, z którym "
                "zrobisz dolną granicę przy RPE z planu."
            ),
            _list(
                "Dobijaj powtórzenia z treningu na trening, aż zrobisz górną granicę we "
                "wszystkich seriach.",
                "Wtedy dołóż najmniejszy krok (2,5 kg na sztangę, 1–2 kg na hantle) i wróć do "
                "dolnej granicy.",
                "Podpowiedź na karcie ćwiczenia liczy to za Ciebie z ostatniego wpisu.",
            ),
        ],
    }


def _common_rules() -> list[dict]:
    return [
        {
            "title": "Skala RPE",
            "blocks": [
                _list(
                    "RPE 10: nie dałbyś rady zrobić ani jednego powtórzenia więcej.",
                    "RPE 8: zostały ok. 2 powtórzenia w zapasie.",
                    "RPE 7: zostały ok. 3 powtórzenia, tempo nadal dobre.",
                    "RPE 6 i mniej: rozgrzewka albo tydzień rozładowania.",
                )
            ],
        },
        {
            "title": "Zły dzień i przerwy",
            "blocks": [
                _list(
                    "Słaby dzień: zostań przy ciężarze z poprzedniego treningu albo zrób o jedną "
                    "serię mniej.",
                    "Opuszczony trening: zrób następny z kolei, nie nadrabiaj dwóch naraz.",
                    "Przerwa ponad tydzień: wróć z ciężarem o ok. 10% niższym i odbuduj go w 1–2 "
                    "tygodnie.",
                    "Ból stawu (nie zmęczenie mięśni): przerwij ćwiczenie i wybierz zamiennik.",
                )
            ],
        },
    ]


# ---------------------------------------------------------------- plan z AI (etap 7, krok 3)
#
# Model dostaje tylko dozwolone klucze ćwiczeń i zwraca szkic jednego tygodnia. Kod traktuje
# go jak dane od użytkownika: nieznane i zakazane ćwiczenia odpadają albo dostają zamiennik,
# serie i powtórzenia wracają do zakresów, dzień mieści się w czasie sesji, dni tygodnia
# omijają inny sport, a tygodnie z rozładowaniem rozwija ten sam kod co w gotowych planach.


class AiPlanInvalid(ValueError):
    """Szkicu z AI nie da się poprawić w plan (zła liczba dni, dzień bez ćwiczeń)."""


@dataclass
class AiItem(Item):
    reps: str | None = None
    note: str | None = None


AI_NAME_MAX = 60
AI_TITLE_MAX = 40
AI_NOTE_MAX = 160
AI_TEXT_MAX = 900
AI_MAX_EXERCISES = 10  # na dzień, przed przycinaniem do czasu
_REPS = re.compile(r"^\s*(\d{1,2})\s*(?:[-–—]\s*(\d{1,2}))?\s*$")


def _text(value: object, limit: int) -> str:
    """Tekst od modelu: jedna linia bez nadmiarowych spacji, przycięty do limitu."""
    text = " ".join(str(value or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _clean_reps(raw: object, ex: ExerciseDef, role: str, constraints: Constraints) -> str:
    """Zakres powtórzeń z AI (np. „8-10”), a bez poprawnego zakresu domyślny dla roli."""
    if ex.key in CORE_REPS:
        return CORE_REPS[ex.key]
    match = _REPS.match(str(raw or ""))
    if match:
        low, high = int(match[1]), int(match[2] or match[1])
        if 1 <= low <= high <= 30:
            return f"{low}-{high}" if high != low else str(low)
    return _reps_for(ex, role, constraints)


def _slot_of(ex: ExerciseDef) -> str:
    """Miejsce z gotowych planów, w którym występuje ćwiczenie (np. ciężkie nogi)."""
    return next((slot for slot, keys in SLOTS.items() if ex.key in keys), ex.pattern)


def _why_not(ex: ExerciseDef, answers: BuilderAnswers) -> str:
    if not equipment_allows(answers.equipment, ex.equipment):
        return f"wymaga sprzętu spoza wyboru ({EQUIPMENT_LABELS[answers.equipment].lower()})"
    hurt = sorted(ex.avoid_injuries & answers.injuries)
    return "obciąża: " + ", ".join(INJURY_LABELS[i].lower() for i in hurt)


def _substitute(ex: ExerciseDef, allowed: frozenset[str], used: set[str]) -> ExerciseDef | None:
    """Pierwsze dozwolone ćwiczenie tego samego wzorca, najlepiej na tę samą partię."""
    options = [e for e in CATALOG if e.key in allowed and e.key not in used]
    same = [e for e in options if e.pattern == ex.pattern]
    best = [e for e in same if e.muscle_group == ex.muscle_group]
    return (best or same or [None])[0]


def _cap_weekly_sets(days: list[list[Item]], constraints: Constraints, report: Report) -> None:
    """Serie tygodniowo na partię najwyżej do górnej granicy dla stażu (+ bonus priorytetu)."""
    top = constraints.weekly_sets_per_group[1]
    totals: dict[str, int] = {}
    for items in days:
        for i in items:
            totals[i.exercise.muscle_group] = totals.get(i.exercise.muscle_group, 0) + i.sets
    for group, total in totals.items():
        limit = top + (PRIORITY_BONUS_SETS if group in constraints.priority_groups else 0)
        if total <= limit:
            continue
        # Najpierw akcesoria i ćwiczenia drugie od końca tygodnia, na końcu główne.
        order = [
            i
            for role in ("accessory", "secondary", "main")
            for items in reversed(days)
            for i in reversed(items)
            if i.role == role and i.exercise.muscle_group == group
        ]
        for item in order:
            while total > limit and item.sets > MIN_SETS:
                item.sets -= 1
                total -= 1
        # Nadal za dużo: odpadają akcesoria i ćwiczenia drugie tej partii (dzień nie zostaje pusty).
        for item in order:
            if total <= limit or item.role == "main":
                break
            items = next(x for x in days if any(i is item for i in x))
            if len(items) > 1:
                items.remove(item)
                total -= item.sets
        report.note(
            f"{MUSCLE_GROUPS.get(group, group)}: serie zmniejszone do {total} tygodniowo "
            "(górna granica dla stażu)."
        )


def _ai_schedule(
    days: list[list[Item]],
    wishes: list[object],
    answers: BuilderAnswers,
    constraints: Constraints,
    report: Report,
) -> list[tuple[int, int]]:
    """Dzień tygodnia dla każdego dnia z AI: wybrane przez użytkownika, inaczej propozycja
    modelu, a gdy ta koliduje z innym sportem albo jest błędna, najbliższy dobry układ."""
    n = len(days)
    sport = set(constraints.avoid_weekdays)
    heavy = [any(i.slot in HEAVY_LEG_SLOTS and i.role == "main" for i in items) for items in days]
    valid = (
        all(isinstance(w, int) and not isinstance(w, bool) and 0 <= w <= 6 for w in wishes)
        and len(set(wishes)) == n
    )
    # Kolejność dni planu: tak jak model rozłożył je w tygodniu.
    order = sorted(range(n), key=lambda i: (wishes[i], i)) if valid else list(range(n))

    def penalty(weekdays: Sequence[int]) -> float:
        run = set(weekdays)
        score = sum(5 for d in weekdays if d in sport)
        score += sum(
            3 for d, i in zip(weekdays, order, strict=True) if heavy[i] and (d + 1) % 7 in sport
        )
        score += sum(2 for d in weekdays if (d + 1) % 7 in run and (d + 2) % 7 in run)
        return score

    chosen = constraints.training_weekdays
    if chosen is not None and len(chosen) == n:
        report.note("Treningi w wybrane dni tygodnia.")
        return list(zip(chosen, order, strict=True))
    if chosen is not None:
        report.warn(
            f"Wybrano {len(chosen)} dni tygodnia przy {n} treningach: dni ułożono automatycznie."
        )
    wanted = sorted(wishes) if valid else list(DEFAULT_WEEKDAYS[n])
    best = min(
        itertools.combinations(range(7), n),
        key=lambda days_: (penalty(days_) + 0.1 * len(set(days_) - set(wanted)), days_),
    )
    if not valid:
        report.warn("Model nie podał poprawnych dni tygodnia: ułożono je automatycznie.")
    elif list(best) != wanted:
        report.note(
            "Dni tygodnia z propozycji AI przesunięte, żeby nie wypadały w dni innego sportu "
            "ani trzy dni z rzędu."
        )
    if any(d in sport for d in best):
        report.warn(
            "Część treningów wypada w dni innego sportu: zrób wtedy siłownię przed drugim "
            "treningiem albo kilka godzin od niego."
        )
    return list(zip(best, order, strict=True))


def compile_ai_blueprint(
    blueprint: Mapping, answers: BuilderAnswers, constraints: Constraints | None = None
) -> BuildResult:
    """Szkic tygodnia od modelu (`AiPlanBlueprint` jako słownik) -> plan jak z `build_preset`.

    Nic z odpowiedzi modelu nie trafia do planu bez sprawdzenia: ćwiczenia tylko z katalogu
    i dozwolone dla sprzętu i ograniczeń, serie 2–5, poprawne zakresy powtórzeń, czas dnia
    w budżecie sesji. Rzuca `AiPlanInvalid`, gdy szkicu nie da się naprawić.
    """
    constraints = constraints or compute_constraints(answers)
    report = Report()
    raw_days = list(blueprint.get("days") or [])
    n = answers.days_per_week
    if len(raw_days) != n:
        raise AiPlanInvalid(f"Model ułożył {len(raw_days)} dni treningowe zamiast {n}.")

    days: list[list[Item]] = []
    titles: list[str] = []
    wishes: list[object] = []
    clamped = False
    for index, raw in enumerate(raw_days):
        title = _text(raw.get("title"), AI_TITLE_MAX) or f"Trening {DAY_CODES[index]}"
        used: set[str] = set()
        items: list[Item] = []
        exercises = list(raw.get("exercises") or [])
        if len(exercises) > AI_MAX_EXERCISES:
            report.warn(f"„{title}”: za dużo ćwiczeń, zostało {AI_MAX_EXERCISES} pierwszych.")
        for ex_raw in exercises[:AI_MAX_EXERCISES]:
            key = str(ex_raw.get("exercise_key") or "").strip()
            ex = BY_KEY.get(key)
            if ex is None:
                report.warn(f"Ćwiczenie spoza katalogu („{_text(key, 40)}”): pominięte.")
                continue
            if ex.key not in constraints.allowed_keys:
                sub = _substitute(ex, constraints.allowed_keys, used)
                if sub is None:
                    report.warn(f"„{ex.name}” {_why_not(ex, answers)}: pominięte, brak zamiennika.")
                    continue
                report.warn(f"„{ex.name}” {_why_not(ex, answers)}: zamienione na „{sub.name}”.")
                ex = sub
            if ex.key in used:
                report.warn(f"„{ex.name}” dwa razy w dniu „{title}”: powtórka pominięta.")
                continue
            used.add(ex.key)
            role = ex_raw.get("role") if ex_raw.get("role") in ROLES else "accessory"
            try:
                asked = int(ex_raw.get("sets"))
            except (TypeError, ValueError):
                asked = BASE_SETS[role]
            sets = max(MIN_SETS, min(MAX_SETS, asked))
            clamped |= sets != asked
            hit = (
                _slot_of(ex) in SBD_SLOTS and role == "main"
                if answers.priority == "sbd"
                else ex.muscle_group in constraints.priority_groups
            )
            items.append(
                AiItem(
                    ex,
                    _slot_of(ex),
                    role,
                    sets,
                    priority=hit,
                    reps=_clean_reps(ex_raw.get("reps"), ex, role, constraints),
                    note=_text(ex_raw.get("note"), AI_NOTE_MAX) or None,
                )
            )
        if not items:
            raise AiPlanInvalid(f"Dzień „{title}” nie ma żadnego dozwolonego ćwiczenia.")
        days.append(items)
        titles.append(title)
        wishes.append(raw.get("weekday"))
    if clamped:
        report.note(f"Liczbę serii poprawiono do zakresu {MIN_SETS}–{MAX_SETS} na ćwiczenie.")

    _cap_weekly_sets(days, constraints, report)
    trimmed = False
    for items in days:
        before = sum(i.sets for i in items), len(items)
        _fit(items, answers.goal, answers.session_minutes)
        trimmed |= (sum(i.sets for i in items), len(items)) != before
    if trimmed:
        report.note(
            f"Sesje skrócone do ok. {answers.session_minutes} min: mniej ćwiczeń izolowanych i "
            "serii, ruchy podstawowe zostają."
        )

    schedule = _ai_schedule(days, wishes, answers, constraints, report)
    split_label = _text(blueprint.get("split_label"), AI_TITLE_MAX) or f"Plan z AI {n}×"
    name = _text(blueprint.get("plan_name"), AI_NAME_MAX) or (
        f"{split_label} · {GOAL_LABELS[answers.goal]}"
    )
    rationale = _text(blueprint.get("rationale"), AI_TEXT_MAX)
    progression = _text(blueprint.get("progression_note"), AI_TEXT_MAX)
    deload = _text(blueprint.get("deload_note"), AI_TEXT_MAX)

    def rules(r: Report) -> list[dict]:
        why = [
            _p(
                f"{split_label}. Cel: {GOAL_LABELS[answers.goal].lower()}, "
                f"{answers.days_per_week} treningi w tygodniu po ok. {answers.session_minutes} min."
            )
        ]
        if rationale:
            why.insert(0, _p(rationale))
        if r.adaptations:
            why.append(_list(*r.adaptations))
        out = [{"title": "Dlaczego taki plan", "blocks": why}, _progression_rules(progression)]
        if deload and _deload_weeks(answers.weeks):
            out.append({"title": "Rozładowanie", "blocks": [_p(deload)]})
        return [*out, *_common_rules()]

    result = _assemble(
        days,
        titles,
        schedule,
        answers,
        constraints,
        report,
        name=name,
        split_label=split_label,
        source="ai",
        archetype="ai",
        rules=rules,
    )
    return replace(result, rationale=rationale or None)


# ---------------------------------------------------------------- plan własny (etap 7, krok 4)
#
# Użytkownik sam wybiera dni, ćwiczenia (z katalogu albo własne), serie, powtórzenia i RPE.
# Kod niczego nie zmienia po cichu: błędne dane to `ManualPlanInvalid` z komunikatem, a uwagi
# o układzie (objętość, czas, brakujące partie, proporcje, regeneracja) to ostrzeżenia
# z `analyze_manual_plan`. Ta sama analiza zasila opcjonalną ocenę AI, więc model niczego
# nie liczy sam. Działa bez AI.


class ManualPlanInvalid(ValueError):
    """Planu ułożonego samodzielnie nie da się zapisać (komunikat dla użytkownika)."""


@dataclass(frozen=True)
class ManualExercise:
    """Ćwiczenie z katalogu (`exercise_key`) albo własne (`name` i partia)."""

    exercise_key: str | None = None
    name: str | None = None
    muscle_group: str | None = None  # własne ćwiczenie; inna wartość niż partia = „Inne”
    sets: int = 3
    reps: str = "8-10"
    rpe: str | None = None
    increment_kg: float | None = None  # brak = krok z katalogu, dla własnego 2,5 kg
    note: str | None = None


@dataclass(frozen=True)
class ManualDay:
    title: str
    weekday: int  # 0 = poniedziałek
    exercises: tuple[ManualExercise, ...]


@dataclass(frozen=True)
class ManualPlanInput:
    name: str
    weeks: int
    start_date: dt.date
    days: tuple[ManualDay, ...]
    goal: str = "hypertrophy"  # czas przerw, opis bloku i kontekst oceny AI
    experience: str = "intermediate"


@dataclass
class ManualItem(AiItem):
    rpe: str | None = None
    increment_kg: float = 2.5


MANUAL_MAX_DAYS = 6
MANUAL_MAX_EXERCISES = 12
MANUAL_SETS = (1, 10)
MANUAL_NAME_MAX = 128
MANUAL_INCREMENT_MAX = 50.0
DEFAULT_INCREMENT_KG = 2.5
# Szacunek czasu nie ma budżetu sesji; ta wartość ustawia tylko rozgrzewkę (8 min).
MANUAL_SESSION_MINUTES = 60
WEEKDAY_SHORT = ("Pn", "Wt", "Śr", "Cz", "Pt", "So", "Nd")
_MANUAL_REPS = re.compile(
    r"^(\d{1,3})(?:\s*[-–—]\s*(\d{1,3}))?(?:\s*(s|sek|min|m))?$", re.IGNORECASE
)
_CATALOG_BY_NAME = {e.name.casefold(): e for e in CATALOG}

# Analiza układu
HIGH_WEEKLY_SETS = 20  # serii tygodniowo na partię
LONG_DAY_MINUTES = 90
CONSECUTIVE_MIN_SETS = 4  # tyle serii partii w dniu to już praca, po której trzeba odpocząć
BIG_GROUPS = ("quads", "hamstrings", "glutes", "back", "chest", "shoulders")
FAMILIES = {
    "Nogi": ("quads", "hamstrings", "glutes"),
    "Plecy": ("back",),
    "Klatka": ("chest",),
    "Barki": ("shoulders",),
}


def _manual_reps(raw: object) -> str | None:
    """„8-10”, „5”, „30-45 s”, „20 m”; inny zapis albo zakres od większej liczby to brak."""
    match = _MANUAL_REPS.match(" ".join(str(raw or "").split()))
    if not match:
        return None
    low, high = int(match[1]), int(match[2] or match[1])
    if not 1 <= low <= high:
        return None
    text = f"{low}-{high}" if high != low else str(low)
    return f"{text} {match[3].lower()}" if match[3] else text


def _manual_rpe(raw: object) -> str | None:
    """RPE od 1 do 10: liczba albo zakres („8”, „7-8”, „7,5”)."""
    text = " ".join(str(raw or "").split()).replace("–", "-").replace("—", "-")
    span = parse_range(text)
    if span is None or not 1 <= span[0] <= span[1] <= 10:
        return None
    return text.replace(" ", "")


def _manual_exercise(
    exercise: ManualExercise, title: str, custom: dict[str, ExerciseDef]
) -> tuple[ExerciseDef, bool]:
    """Ćwiczenie z katalogu albo własne; zwraca (definicja, czy własne)."""
    if exercise.exercise_key:
        known = BY_KEY.get(exercise.exercise_key)
        if known is None:
            raise ManualPlanInvalid(
                f"Dzień „{title}”: nieznane ćwiczenie z katalogu ({exercise.exercise_key})."
            )
        return known, False
    name = _text(exercise.name, AI_NAME_MAX)
    if not name:
        raise ManualPlanInvalid(f"Dzień „{title}”: ćwiczenie bez nazwy.")
    if known := _CATALOG_BY_NAME.get(name.casefold()):
        return known, False  # nazwa z katalogu: ta sama karta, wskazówka i partia
    group = exercise.muscle_group if exercise.muscle_group in MUSCLE_GROUPS else OTHER_GROUP
    # To samo własne ćwiczenie w kilku dniach ma jedną definicję (partię z pierwszego).
    defined = custom.setdefault(
        name.casefold(),
        ExerciseDef(
            key="",
            name=name,
            muscle_group=group,
            pattern="custom",
            equipment="dumbbells_only",
            avoid_injuries=frozenset(),
            increment_kg=DEFAULT_INCREMENT_KG,
            is_compound=False,
            cue="",
        ),
    )
    return defined, True


def _manual_role(ex: ExerciseDef, custom: bool, main_taken: bool) -> str:
    """Rola do szacunku czasu: pierwszy ruch wielostawowy dnia jest główny."""
    if custom:
        return "secondary"  # nie wiemy, czy wielostawowe: czas pośrodku
    if ex.is_compound and ex.pattern != "core":
        return "secondary" if main_taken else "main"
    return "accessory"


def _trainings(n: int) -> str:
    return "trening" if n == 1 else "treningi" if 2 <= n <= 4 else "treningów"


def compile_manual_plan(spec: ManualPlanInput) -> BuildResult:
    """Plan ułożony samodzielnie -> plik planu ogólnego, podsumowanie i ostrzeżenia."""
    if spec.weeks not in BLOCK_WEEKS:
        raise ManualPlanInvalid("Długość bloku to 4, 6, 8 albo 12 tygodni.")
    if spec.goal not in GOALS or spec.experience not in EXPERIENCE:
        raise ManualPlanInvalid("Nieznany cel albo staż.")
    if not 1 <= len(spec.days) <= MANUAL_MAX_DAYS:
        raise ManualPlanInvalid(f"Plan ma od 1 do {MANUAL_MAX_DAYS} dni treningowych.")
    seen_weekdays: set[int] = set()
    for d in spec.days:
        if not 0 <= d.weekday <= 6:
            raise ManualPlanInvalid("Dzień tygodnia to liczba od 0 (poniedziałek) do 6.")
        if d.weekday in seen_weekdays:
            raise ManualPlanInvalid(
                "Dwa dni treningowe wypadają w ten sam dzień tygodnia "
                f"({WEEKDAY_SHORT[d.weekday]})."
            )
        seen_weekdays.add(d.weekday)

    custom: dict[str, ExerciseDef] = {}
    days: list[list[Item]] = []
    titles: list[str] = []
    for n, d in enumerate(spec.days, 1):
        title = _text(d.title, AI_TITLE_MAX) or f"Dzień {n}"
        if not d.exercises:
            raise ManualPlanInvalid(f"„{title}” nie ma ćwiczeń.")
        if len(d.exercises) > MANUAL_MAX_EXERCISES:
            raise ManualPlanInvalid(
                f"Dzień „{title}” ma więcej niż {MANUAL_MAX_EXERCISES} ćwiczeń."
            )
        items: list[Item] = []
        names: set[str] = set()
        main_taken = False
        for exercise in d.exercises:
            ex, is_custom = _manual_exercise(exercise, title, custom)
            where = f"„{ex.name}” ({title})"
            if ex.name in names:
                raise ManualPlanInvalid(f"„{ex.name}” jest dwa razy w dniu „{title}”.")
            names.add(ex.name)
            if not MANUAL_SETS[0] <= exercise.sets <= MANUAL_SETS[1]:
                raise ManualPlanInvalid(f"{where}: liczba serii od 1 do 10.")
            reps = _manual_reps(exercise.reps)
            if reps is None:
                raise ManualPlanInvalid(
                    f"{where}: powtórzenia zapisz jako liczbę albo zakres, np. 5, 8-10 albo "
                    "30-45 s."
                )
            rpe = None
            if str(exercise.rpe or "").strip():
                rpe = _manual_rpe(exercise.rpe)
                if rpe is None:
                    raise ManualPlanInvalid(
                        f"{where}: RPE to liczba albo zakres od 1 do 10, np. 8 albo 7-8."
                    )
            increment = exercise.increment_kg
            if increment is None:
                increment = ex.increment_kg
            elif not 0 < increment <= MANUAL_INCREMENT_MAX:
                raise ManualPlanInvalid(f"{where}: krok ciężaru od 0 do 50 kg.")
            role = _manual_role(ex, is_custom, main_taken)
            main_taken = main_taken or role == "main"
            items.append(
                ManualItem(
                    exercise=ex,
                    slot="manual",
                    role=role,
                    sets=exercise.sets,
                    reps=reps,
                    note=_text(exercise.note, AI_NOTE_MAX) or None,
                    rpe=rpe,
                    increment_kg=float(increment),
                )
            )
        days.append(items)
        titles.append(title)

    n = len(days)
    answers = BuilderAnswers(
        goal=spec.goal,
        experience=spec.experience,
        days_per_week=n,
        session_minutes=MANUAL_SESSION_MINUTES,
        equipment="full_gym",
        start_date=spec.start_date,
        weeks=spec.weeks,
    )

    def rules(report: Report) -> list[dict]:
        why = [
            _p(
                f"Własny układ: {n} {_trainings(n)} w tygodniu, cel: "
                f"{GOAL_LABELS[spec.goal].lower()}. Ćwiczenia, serie, powtórzenia i RPE "
                "ustawiłeś sam; aplikacja liczy czas sesji i serie na partię i podpowiada "
                "progresję na karcie ćwiczenia."
            )
        ]
        if report.adaptations:
            why.append(_list(*report.adaptations))
        return [{"title": "O planie", "blocks": why}, _progression_rules(), *_common_rules()]

    result = _assemble(
        days,
        titles,
        [(d.weekday, i) for i, d in enumerate(spec.days)],
        answers,
        compute_constraints(answers),
        Report(),
        name=_text(spec.name, MANUAL_NAME_MAX) or "Własny plan",
        split_label=f"Własny plan {n}×",
        source="manual",
        archetype="manual",
        rules=rules,
    )
    return replace(result, warnings=(*result.warnings, *analyze_manual_plan(result, spec)))


def analyze_manual_plan(result: BuildResult, spec: ManualPlanInput) -> list[str]:
    """Ostrzeżenia o układzie z policzonych liczb (bez AI): objętość, czas, brakujące duże
    partie, proporcje pchanie/przyciąganie i przód/tył uda, ta sama partia dzień po dniu
    (także niedziela -> poniedziałek, bo tydzień się powtarza)."""
    warnings: list[str] = []
    totals = {w.group: w.sets for w in result.summary.weekly_sets}
    week = result.plan["weeks"][0]["days"]
    start = spec.start_date.weekday()

    for w in result.summary.weekly_sets:
        if w.sets > HIGH_WEEKLY_SETS:
            warnings.append(
                f"{w.label}: {w.sets} serii tygodniowo to bardzo dużo (zwykle 10–20). Zmniejsz "
                "serie albo rozłóż je na więcej dni."
            )
    for d in week:
        if d["minutes"] > LONG_DAY_MINUTES:
            warnings.append(
                f"{WEEKDAY_SHORT[(start + d['day_offset']) % 7]} „{d['title']}” trwa ok. "
                f"{d['minutes']} min. Powyżej {LONG_DAY_MINUTES} min trudno utrzymać jakość "
                "serii: przenieś część ćwiczeń na inny dzień albo zmniejsz serie."
            )

    missing = [MUSCLE_GROUPS[g] for g in BIG_GROUPS if not totals.get(g)]
    if missing:
        warnings.append(
            f"Bez serii w tygodniu: {', '.join(missing)}. Jeśli to nie jest celowe (np. inny "
            "sport), dodaj choć jedno ćwiczenie."
        )

    push = totals.get("chest", 0) + totals.get("shoulders", 0)
    pull = totals.get("back", 0)
    if pull and push >= 6 and push > 2 * pull:
        warnings.append(
            f"Pchanie (klatka i barki: {push} serii) przeważa ponad dwa razy nad plecami "
            f"({pull}). Dodaj wiosłowanie albo podciąganie dla równowagi barków."
        )
    quads, hams = totals.get("quads", 0), totals.get("hamstrings", 0)
    if hams and quads >= 6 and quads > 2 * hams:
        warnings.append(
            f"Przód uda ({quads} serii czworogłowych) przeważa ponad dwa razy nad tyłem "
            f"({hams} serii dwugłowych). Dodaj uginanie nóg albo martwy ciąg na prostych nogach."
        )
    elif quads and hams >= 6 and hams > 2 * quads:
        warnings.append(
            f"Tył uda ({hams} serii dwugłowych) przeważa ponad dwa razy nad przodem ({quads} "
            "serii czworogłowych). Dodaj przysiad, wykroki albo prostowanie nóg."
        )

    by_weekday: dict[int, tuple[str, dict[str, int]]] = {}
    for d in week:
        load: dict[str, int] = {}
        for e in d["exercises"]:
            for family, groups in FAMILIES.items():
                if e.get("muscle_group") in groups:
                    load[family] = load.get(family, 0) + int(e["sets"])
        by_weekday[(start + d["day_offset"]) % 7] = (d["title"], load)
    for weekday in sorted(by_weekday):
        following = (weekday + 1) % 7
        if following not in by_weekday:
            continue
        (first, a), (second, b) = by_weekday[weekday], by_weekday[following]
        for family in FAMILIES:
            if (
                a.get(family, 0) >= CONSECUTIVE_MIN_SETS
                and b.get(family, 0) >= CONSECUTIVE_MIN_SETS
            ):
                warnings.append(
                    f"{family} dzień po dniu: {WEEKDAY_SHORT[weekday]} „{first}” i "
                    f"{WEEKDAY_SHORT[following]} „{second}”. Mięśnie potrzebują zwykle ok. 48 h: "
                    "rozsuń te dni albo odciąż jeden z nich."
                )
    return warnings


def manual_spec_from_plan(
    plan: Mapping, goal: str = "hypertrophy", experience: str = "intermediate"
) -> ManualPlanInput:
    """Plan z podglądu (od przeglądarki) z powrotem w dane wejściowe. Ocena AI liczy z nich
    podsumowanie i ostrzeżenia od nowa, zamiast wierzyć liczbom z przeglądarki."""
    try:
        meta = plan["meta"]
        start = dt.date.fromisoformat(str(meta["start_date"]))
        catalog = plan.get("exercises") or {}
        days = []
        for d in plan["weeks"][0]["days"]:
            exercises = []
            for e in d["exercises"]:
                name = str(e["name"])
                key = (catalog.get(name) or {}).get("key")
                common = {
                    "sets": int(e["sets"]),
                    "reps": str(e["reps"]),
                    "rpe": e.get("rpe"),
                    "increment_kg": e.get("increment_kg"),
                    "note": e.get("note"),
                }
                if key in BY_KEY:
                    exercises.append(ManualExercise(exercise_key=key, **common))
                else:
                    exercises.append(
                        ManualExercise(name=name, muscle_group=e.get("muscle_group"), **common)
                    )
            weekday = (start.weekday() + int(d["day_offset"])) % 7
            days.append(ManualDay(str(d.get("title") or ""), weekday, tuple(exercises)))
        return ManualPlanInput(
            name=str(meta.get("name") or ""),
            weeks=len(plan["weeks"]),
            start_date=start,
            days=tuple(days),
            goal=goal,
            experience=experience,
        )
    except (KeyError, IndexError, TypeError, ValueError, AttributeError) as exc:
        raise ManualPlanInvalid(
            "Plan z podglądu ma nieprawidłowy format. Wróć do edycji i pokaż podgląd ponownie."
        ) from exc
