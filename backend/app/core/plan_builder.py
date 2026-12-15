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
"""

import datetime as dt
import itertools
from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from app.core.exercise_catalog import BY_KEY, CATALOG, ExerciseDef, is_allowed
from app.core.progression import MUSCLE_GROUPS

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
            "AI”, gdy będzie dostępna."
        )

    # 5. Dni tygodnia i tygodnie.
    schedule = _schedule(archetype, answers, constraints, report)
    template_index = {id(t): i for i, t in enumerate(archetype.days)}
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
        (((weekday - start_weekday) % 7, template) for weekday, template in schedule),
        key=lambda pair: pair[0],
    )
    weeks = []
    for n in range(1, answers.weeks + 1):
        deload = n in deloads
        block = "deload" if deload else ("b2" if answers.weeks == 12 and n > 6 else "b1")
        week_days = []
        for position, (offset, template) in enumerate(offsets):
            items = days[template_index[id(template)]]
            timed = [replace(i, sets=_deload_sets(i.sets)) for i in items] if deload else items
            week_days.append(
                {
                    "code": DAY_CODES[position],
                    "title": template.title,
                    # Szacunek z serii tego tygodnia (nagłówek sesji, cel płynów), nie budżet.
                    "minutes": round(day_minutes(timed, answers.goal, answers.session_minutes)),
                    "day_offset": offset,
                    "exercises": [_item(i, constraints, deload) for i in items],
                }
            )
        week = {"id": f"p{n:02d}", "block": block, "days": week_days}
        if deload:
            week["note"] = "Tydzień lżejszy: mniej serii, RPE niżej, ciężar jak tydzień wcześniej."
        weeks.append(week)

    split_label = archetype.label
    name = f"{split_label} · {GOAL_LABELS[answers.goal]}"
    used = {i.exercise for items in days for i in items}
    plan = {
        "meta": {
            "name": name,
            "mode": "general",
            "source": "preset",
            "archetype": archetype.key,
            "start_date": answers.start_date.isoformat(),
        },
        "blocks": blocks,
        "exercises": {
            e.name: {"key": e.key, "muscle_group": e.muscle_group, "cue": e.cue}
            for e in sorted(used, key=lambda e: e.name)
        },
        "notes": {"rules": _rules(archetype, answers, report)},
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
            WeeklySets(g, MUSCLE_GROUPS[g], totals[g]) for g in MUSCLE_GROUPS if totals.get(g)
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
        "reps": _reps_for(item.exercise, item.role, constraints),
        "muscle_group": item.exercise.muscle_group,
        "increment_kg": item.exercise.increment_kg,
    }
    if item.exercise.pattern != "core":
        out["rpe"] = DELOAD_RPE[role_index] if deload else constraints.rpe[item.role]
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
        {
            "title": "Podwójna progresja",
            "blocks": [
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
        },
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
