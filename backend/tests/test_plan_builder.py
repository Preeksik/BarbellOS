"""Gotowe plany ogólne z kwestionariusza (etap 7, krok 2): katalog, ograniczenia i silnik."""

import datetime as dt
import itertools

import pytest

from app.core import progression
from app.core import season as s
from app.core.exercise_catalog import BY_KEY, CATALOG, EQUIPMENT, INJURIES, catalog_errors
from app.core.plan_builder import (
    ARCHETYPES,
    GOALS,
    MIN_SETS,
    SLOTS,
    BuilderAnswers,
    Item,
    _fit,
    build_preset,
    choose_archetype,
    compute_constraints,
    day_minutes,
)

START = dt.date(2026, 12, 21)


def answers(**over) -> BuilderAnswers:
    base = {
        "goal": "hypertrophy",
        "experience": "intermediate",
        "days_per_week": 4,
        "session_minutes": 75,
        "equipment": "full_gym",
        "start_date": START,
        "weeks": 8,
    }
    base.update(over)
    return BuilderAnswers(**base)


def exercises(plan: dict, week: int = 0):
    for day in plan["weeks"][week]["days"]:
        for item in day["exercises"]:
            yield day, item, BY_KEY[plan["exercises"][item["name"]]["key"]]


def total_sets(plan: dict, week: int = 0) -> int:
    return sum(item["sets"] for _, item, _ in exercises(plan, week))


def check(result, a: BuilderAnswers) -> None:
    plan = result.plan
    assert s.plan_errors(plan) == [], s.plan_errors(plan)
    assert s.plan_mode(plan) == "general"
    season = s.build_season(plan, None, None)
    assert len(season) == a.weeks
    assert all(len(w.sessions) == a.days_per_week for w in season)
    # Treningi tygodnia mieszczą się w jego 7 dniach od startu, po kolei.
    for i, week in enumerate(season):
        first = a.start_date + dt.timedelta(days=7 * i)
        dates = [slot.date for slot in week.sessions]
        assert dates == sorted(dates) and first <= dates[0] and dates[-1] < first + dt.timedelta(7)
    for week in range(a.weeks):
        for _, item, ex in exercises(plan, week):
            assert ex.equipment in EQUIPMENT[: EQUIPMENT.index(a.equipment) + 1], ex.key
            assert not ex.avoid_injuries & a.injuries, (ex.key, a.injuries)
            assert item["muscle_group"] in progression.MUSCLE_GROUPS
    for minutes in result.day_minutes:
        assert minutes <= a.session_minutes, (minutes, a)
    assert result.summary.est_minutes <= a.session_minutes
    # Każdy dzień ma co najmniej jeden ruch wielostawowy.
    for day in plan["weeks"][0]["days"]:
        assert any(
            BY_KEY[plan["exercises"][e["name"]]["key"]].is_compound for e in day["exercises"]
        )


def test_catalog_is_consistent():
    assert 70 <= len(CATALOG) <= 85
    assert catalog_errors() == []
    for slot, keys in SLOTS.items():
        assert all(k in BY_KEY for k in keys), slot


@pytest.mark.parametrize(
    ("goal", "days", "equipment"), list(itertools.product(GOALS, range(2, 7), EQUIPMENT))
)
def test_matrix_goal_days_equipment(goal, days, equipment):
    for injury in (None, *INJURIES):
        a = answers(
            goal=goal,
            days_per_week=days,
            equipment=equipment,
            injuries=frozenset({injury}) if injury else frozenset(),
        )
        check(build_preset(a), a)


@pytest.mark.parametrize("sport", ["endurance", "combat", "team_sport", "other"])
@pytest.mark.parametrize("days", range(2, 7))
def test_matrix_other_sport_short_sessions(sport, days):
    for minutes, weeks in ((30, 4), (45, 12), (90, 6)):
        a = answers(
            days_per_week=days,
            session_minutes=minutes,
            weeks=weeks,
            other_sport=sport,
            other_sport_sessions=3,
            other_sport_weekdays=(2, 5),
            injuries=frozenset({"knees", "low_back"}),
            equipment="dumbbells_only",
        )
        check(build_preset(a), a)


def test_all_injuries_together_still_build():
    a = answers(equipment="dumbbells_only", injuries=frozenset(INJURIES), days_per_week=3)
    result = build_preset(a)
    check(result, a)
    assert any("zamiennika" in w or "pominięte" in w for w in result.warnings)


def test_short_sessions_keep_compounds():
    a = answers(session_minutes=30, days_per_week=3, goal="strength")
    result = build_preset(a)
    check(result, a)
    for day in result.plan["weeks"][0]["days"]:
        compounds = [
            e
            for e in day["exercises"]
            if BY_KEY[result.plan["exercises"][e["name"]]["key"]].is_compound
        ]
        assert len(compounds) >= 2, day["title"]
        assert any(e["tier"] == "main" for e in day["exercises"])
    assert any("skrócone" in t for t in result.summary.adaptations)
    long = build_preset(answers(session_minutes=90, days_per_week=3, goal="strength"))
    assert total_sets(long.plan) > total_sets(result.plan)


def test_volume_lower_for_fat_loss_and_frequent_sport():
    base = total_sets(build_preset(answers()).plan)
    assert total_sets(build_preset(answers(goal="fat_loss")).plan) < base
    sport = answers(other_sport="endurance", other_sport_sessions=4)
    assert total_sets(build_preset(sport).plan) < base
    assert any("redukcję" in t for t in build_preset(answers(goal="fat_loss")).summary.adaptations)


def test_experience_scales_sets():
    beginner = total_sets(build_preset(answers(experience="beginner", session_minutes=90)).plan)
    advanced = total_sets(build_preset(answers(experience="advanced", session_minutes=90)).plan)
    assert beginner < advanced


def test_priority_adds_sets_to_group():
    def back_sets(priority: str) -> int:
        result = build_preset(answers(priority=priority, session_minutes=90))
        return next(g.sets for g in result.summary.weekly_sets if g.group == "back")

    assert back_sets("back") == back_sets("balanced") + 3
    sbd = build_preset(answers(priority="sbd", session_minutes=90))
    assert any("trzy boje" in t for t in sbd.summary.adaptations)


def test_deload_at_end_of_blocks():
    plan = build_preset(answers(weeks=12)).plan
    blocks = [w["block"] for w in plan["weeks"]]
    assert blocks[5] == blocks[11] == "deload"
    assert blocks[:5] == ["b1"] * 5 and blocks[6:11] == ["b2"] * 5
    assert total_sets(plan, 5) < total_sets(plan, 4)
    first = plan["weeks"][5]["days"][0]["exercises"][0]
    assert first["rpe"] == "5-6"
    four = build_preset(answers(weeks=4)).plan
    assert "deload" not in {w["block"] for w in four["weeks"]}
    eight = build_preset(answers(weeks=8)).plan
    assert [w["block"] for w in eight["weeks"]][-1] == "deload"


def test_schedule_avoids_other_sport_days():
    a = answers(other_sport="team_sport", other_sport_sessions=2, other_sport_weekdays=(2, 5))
    result = build_preset(a)
    days = result.plan["weeks"][0]["days"]
    offsets = [d["day_offset"] for d in days]
    assert not set(offsets) & {2, 5}
    for d in days:
        heavy = any(e["tier"] == "main" and e["name"] in HEAVY_LEG_NAMES for e in d["exercises"])
        assert not (heavy and (d["day_offset"] + 1) % 7 in {2, 5}), d["title"]
    assert any("innego sportu" in t for t in result.summary.adaptations)


HEAVY_LEG_NAMES = {BY_KEY[k].name for k in SLOTS["squat"] + SLOTS["deadlift"]}


def test_preferred_weekdays_used_or_warned():
    plan = build_preset(answers(days_per_week=3, preferred_weekdays=(1, 3, 6))).plan
    assert [d["day_offset"] for d in plan["weeks"][0]["days"]] == [1, 3, 6]
    wrong = build_preset(answers(days_per_week=3, preferred_weekdays=(1, 3)))
    assert any("dni ułożono automatycznie" in w for w in wrong.warnings)


def test_notes_warning_and_determinism():
    a = answers(notes="Nie lubię wykroków")
    first, second = build_preset(a), build_preset(a)
    assert first.plan == second.plan
    assert any("Ułóż z AI" in w for w in first.warnings)
    assert not build_preset(answers(notes="   ")).warnings


def test_archetype_choice():
    def key(**over) -> str:
        return choose_archetype(answers(**over))[0].key

    assert key(days_per_week=2) == "fbw2"
    assert key(days_per_week=3) == "fbw3"
    assert key(days_per_week=4) == "upper_lower4"
    assert key(days_per_week=4, experience="advanced") == "push_pull4"
    assert key(days_per_week=5) == "ppl5"
    assert key(days_per_week=6) == "ppl6"
    assert key(goal="strength", days_per_week=3) == "sbd3"
    assert key(goal="strength", days_per_week=4) == "sbd4"
    assert key(priority="sbd", days_per_week=4) == "powerbuilding4"
    assert key(goal="sport_support", days_per_week=2) == "sport2"
    assert key(days_per_week=3, other_sport="combat", other_sport_sessions=4) == "sport3"
    assert len(ARCHETYPES) >= 8


def test_constraints_filter_equipment_and_injuries():
    c = compute_constraints(answers(equipment="dumbbells_only", injuries=frozenset({"shoulders"})))
    assert "goblet_squat" in c.allowed_keys
    assert "barbell_back_squat" not in c.allowed_keys  # wymaga sztangi
    assert "db_shoulder_press" not in c.allowed_keys  # barki
    assert c.reps["main"] == "6-10" and c.rpe["main"] == "7-8"
    sport = compute_constraints(
        answers(other_sport="endurance", other_sport_sessions=3, other_sport_weekdays=(5, 2, 2))
    )
    assert sport.avoid_weekdays == (2, 5)
    assert sport.volume_multiplier < compute_constraints(answers()).volume_multiplier
    # Dni innego sportu bez treningów innego sportu nie mają znaczenia.
    assert compute_constraints(answers(other_sport_weekdays=(1,))).avoid_weekdays == ()


def test_generated_plan_works_with_progression():
    plan = build_preset(answers()).plan
    _, item, _ = next(x for x in exercises(plan) if x[2].pattern != "core")
    hint = progression.progression_hint(item, {"kg": 40, "reps": 12, "rpe": 7})
    assert hint is not None
    season = s.build_season(plan, None, None)
    volume = progression.weekly_volume(season, {}, plan)
    assert sum(g.planned for g in volume[0].groups) == total_sets(plan)
    rules = [r["title"] for r in plan["notes"]["rules"]]
    assert rules == ["Dlaczego taki plan", "Podwójna progresja", "Skala RPE", "Zły dzień i przerwy"]


# ---------------------------------------------------------------- poprawki po przeglądzie


WEDNESDAY, SUNDAY = dt.date(2026, 12, 16), dt.date(2026, 12, 20)


def session_dates(plan: dict) -> list[dt.date]:
    return [slot.date for week in s.build_season(plan, None, None) for slot in week.sessions]


@pytest.mark.parametrize("start", [WEDNESDAY, SUNDAY])
def test_start_midweek_keeps_preferred_weekdays(start):
    """Start w środę albo niedzielę: treningi nadal w Pn/Śr/Pt, nic przed datą startu."""
    a = answers(days_per_week=3, preferred_weekdays=(0, 2, 4), start_date=start)
    plan = build_preset(a).plan
    dates = session_dates(plan)
    assert {d.weekday() for d in dates} == {0, 2, 4}
    assert min(dates) >= start
    week1 = plan["weeks"][0]["days"]
    assert [d["code"] for d in week1] == ["A", "B", "C"]
    # Pierwszy trening po starcie to pierwszy dzień planu: kod zgadza się z tytułem.
    assert week1[0]["title"] == "Całe ciało A"
    assert [d["day_offset"] for d in week1] == sorted(d["day_offset"] for d in week1)


@pytest.mark.parametrize("start", [WEDNESDAY, SUNDAY])
def test_start_midweek_still_avoids_other_sport(start):
    """Dni innego sportu to dni tygodnia: start w innym dniu nie przesuwa na nie siłowni."""
    sport = {"other_sport": "team_sport", "other_sport_sessions": 2, "other_sport_weekdays": (2, 5)}
    monday = build_preset(answers(**sport)).plan
    a = answers(**sport, start_date=start)
    plan = build_preset(a).plan
    dates = session_dates(plan)
    assert not {d.weekday() for d in dates} & {2, 5}
    assert {d.weekday() for d in dates} == {d.weekday() for d in session_dates(monday)}
    assert min(dates) >= start
    for week in s.build_season(plan, None, None):
        for slot in week.sessions:
            heavy = any(
                e["tier"] == "main" and e["name"] in HEAVY_LEG_NAMES for e in slot.day["exercises"]
            )
            assert not (heavy and (slot.date.weekday() + 1) % 7 in {2, 5}), slot.day["title"]


def test_fit_lowers_priority_accessory_before_dropping_it():
    """Lekko za długi dzień: akcesorium spoza priorytetu wypada, priorytetowe traci serie."""
    squat, bench = BY_KEY["barbell_back_squat"], BY_KEY["bench_press"]
    lateral, curl = BY_KEY["db_lateral_raise"], BY_KEY["db_curl"]
    items = [
        Item(squat, "squat", "main", 5),
        Item(bench, "bench", "main", 5),
        Item(lateral, "lateral", "accessory", 5, priority=True),
        Item(curl, "biceps", "accessory", 2),
    ]
    assert day_minutes(items, "hypertrophy", 45) > 45
    _fit(items, "hypertrophy", 45)
    assert [i.exercise.key for i in items] == ["barbell_back_squat", "bench_press", lateral.key]
    assert items[2].sets == MIN_SETS
    assert [i.sets for i in items[:2]] == [5, 5]
    assert day_minutes(items, "hypertrophy", 45) <= 45


def test_day_minutes_are_estimates_not_budget():
    """Czas dnia w planie to szacunek z serii (także w rozładowaniu), zgodny z podsumowaniem."""
    a = answers(goal="fat_loss", experience="beginner", days_per_week=3, session_minutes=90)
    result = build_preset(a)
    weeks = result.plan["weeks"]
    base = [d["minutes"] for d in weeks[0]["days"]]
    assert sorted(base) == sorted(result.day_minutes)
    assert max(base) == result.summary.est_minutes < 90
    deload = weeks[-1]
    assert deload["block"] == "deload"
    for normal, light in zip(weeks[0]["days"], deload["days"], strict=True):
        assert light["minutes"] < normal["minutes"]
        sets = sum(e["sets"] for e in light["exercises"])
        assert sets < sum(e["sets"] for e in normal["exercises"])
