"""Plan ogólny (etap 7): kalendarz bez zawodów, podwójna progresja, objętość i rekordy."""

import datetime as dt

import pytest

from app.core import progression as p
from app.core import season as s
from tests.training_plan import make_general_plan, make_plan


def test_build_season_general_without_meet():
    plan = make_general_plan()
    season = s.build_season(plan, None, None)
    assert [w.key for w in season] == ["g01", "g02", "g03"]
    assert [w.phase for w in season] == [1, 1, 1]  # brak fazy w pliku to faza 1
    assert [x.date for x in season[0].sessions] == [dt.date(2026, 11, 30), dt.date(2026, 12, 3)]
    assert (season[2].start, season[2].end) == (dt.date(2026, 12, 14), dt.date(2026, 12, 20))
    assert s.plan_mode(plan) == "general"
    assert s.plan_mode(make_plan()) == "powerlifting"


def test_build_season_without_meet_keeps_relative_days_on_week():
    """Plan trójbojowy bez daty zawodów nie wywraca się: dzień startu liczy się od poniedziałku."""
    season = s.build_season(make_plan(), None, None)
    assert season[2].sessions[0].date == dt.date(2026, 11, 9)


def test_plan_errors_general_needs_no_maxes():
    assert s.plan_errors(make_general_plan()) == []
    plan = make_plan()
    del plan["training_max"]
    assert "Brak maksów treningowych fazy 1 (training_max.phase_1)." in s.plan_errors(plan)


def test_plan_errors_general_rejects_meet_days_and_unknown_mode():
    plan = make_general_plan()
    plan["weeks"][0]["days"][0]["days_before_meet"] = 2
    assert any("plan ogólny nie ma zawodów" in e for e in s.plan_errors(plan))
    plan = make_general_plan()
    plan["meta"]["mode"] = "crossfit"
    assert any("Nieznany tryb planu" in e for e in s.plan_errors(plan))


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("8-10", (8, 10)),
        ("8–10", (8, 10)),
        (" 12 ", (12, 12)),
        (5, (5, 5)),
        ("7,5-8", (7.5, 8)),
        ("10-8", (8, 10)),
        ("30-45 s", None),
        ("AMRAP", None),
        (None, None),
        (True, None),
    ],
)
def test_parse_range(value, expected):
    assert p.parse_range(value) == expected


EX = {"name": "Wyciskanie hantli", "reps": "8-10", "rpe": "7-8", "sets": 3}


def test_hint_adds_weight_at_top_of_range():
    hint = p.progression_hint(EX, {"kg": 30, "reps": 10, "rpe": 8})
    assert (hint.kind, hint.kg, hint.reps) == ("add", 32.5, 8)
    assert hint.text == "Zakres zrobiony: dołóż 2,5 kg → 32,5 × 8"


def test_hint_asks_for_more_reps_inside_range():
    hint = p.progression_hint(EX, {"kg": 30, "reps": 8, "rpe": 7})
    assert (hint.kind, hint.kg, hint.reps) == ("reps", 30, 9)
    assert hint.text == "Dobij powtórzenia: 30 × 9"
    # Poniżej zakresu bez oznak przeciążenia: cel to dolna granica.
    assert p.progression_hint(EX, {"kg": 30, "reps": 6}).reps == 8


def test_hint_holds_when_top_reached_too_hard():
    hint = p.progression_hint(EX, {"kg": 30, "reps": 10, "rpe": 9})
    assert (hint.kind, hint.kg, hint.reps) == ("hold", 30, 10)
    assert "RPE 9" in hint.text


def test_hint_reduces_when_below_range_too_hard():
    hint = p.progression_hint(EX, {"kg": 30, "reps": 6, "rpe": 9.5})
    assert (hint.kind, hint.kg, hint.reps) == ("reduce", 27.5, 8)
    assert hint.text == "Za ciężko: zejdź do 27,5 kg i zrób 8"


def test_hint_step_from_plan_and_without_rpe():
    ex = {"reps": "12-15", "increment_kg": 1}
    hint = p.progression_hint(ex, {"kg": 10, "reps": 15, "rpe": 10})
    assert (hint.kind, hint.kg) == ("add", 11)  # bez RPE w planie nie ma „za ciężko"
    assert p.progression_hint(ex, {"kg": 10, "reps": 15}, step_kg=2).kg == 12


def test_hint_missing_data_gives_nothing():
    assert p.progression_hint(EX, None) is None
    assert p.progression_hint(EX, {"kg": None, "reps": 8}) is None
    assert p.progression_hint(EX, {"kg": 30, "reps": None}) is None
    assert p.progression_hint({"reps": "30-45 s"}, {"kg": 10, "reps": 40}) is None
    assert p.progression_hint({"reps": "AMRAP"}, {"kg": 10, "reps": 12}) is None


def test_muscle_group_from_item_catalog_or_other():
    plan = make_general_plan()
    assert p.muscle_group({"name": "Wiosłowanie"}, plan) == "back"
    assert p.muscle_group({"name": "Wiosłowanie", "muscle_group": "biceps"}, plan) == "biceps"
    assert p.muscle_group({"name": "Plank"}, plan) is None
    assert p.muscle_group({"name": "X", "muscle_group": "neck"}, plan) == "other"
    assert p.group_label("quads") == "Czworogłowe"
    assert p.group_label("other") == "Inne"
    assert p.group_label(None) is None


def _logs():
    return {
        "g01-A": {"entries": {0: {"kg": 30, "reps": 10, "done": True}, 2: {"kg": 10, "reps": 12}}},
        "g01-B": {"entries": {0: {"kg": 40, "reps": 8, "done": True}}},
        "g02-A": {"entries": {0: {"kg": 32.5, "reps": 8, "done": True}}},
    }


def test_weekly_volume_counts_sets_per_group():
    plan = make_general_plan()
    vol = p.weekly_volume(s.build_season(plan, None, None), _logs(), plan)
    assert [w.key for w in vol] == ["g01", "g02", "g03"]
    week = {g.group: (g.done, g.planned) for g in vol[0].groups}
    # Uginanie ma wpis, ale nie jest odhaczone: nie liczy się do zrobionych.
    assert week == {
        "chest": (3, 3),
        "back": (0, 3),
        "biceps": (0, 2),
        "quads": (4, 4),
        "hamstrings": (0, 3),
        "other": (0, 2),
    }
    assert [g.label for g in vol[0].groups][-1] == "Inne"  # „Inne" na końcu
    assert {g.group: g.done for g in vol[1].groups}["chest"] == 3
    assert sum(g.done for g in vol[2].groups) == 0


def test_weekly_volume_skips_attempts():
    plan = make_plan()
    vol = p.weekly_volume(s.build_season(plan, dt.date(2026, 11, 29), None), {}, plan)
    assert sum(g.planned for g in vol[2].groups) == 1  # tylko Face pull, bez podejść


def test_exercise_records_best_weight_then_reps():
    plan = make_general_plan()
    logs = _logs()
    logs["g03-A"] = {"entries": {0: {"kg": 32.5, "reps": 9}, 1: {"kg": "0", "reps": 5}}}
    records = p.exercise_records(s.build_season(plan, None, None), logs, plan)
    by_name = {r.name: r for r in records}
    assert set(by_name) == {"Wyciskanie hantli", "Uginanie", "Przysiad goblet"}
    best = by_name["Wyciskanie hantli"]
    assert (best.kg, best.reps, best.date) == (32.5, 9, dt.date(2026, 12, 14))
    assert by_name["Przysiad goblet"].group == "quads"
    assert records[0].name == "Wyciskanie hantli"  # od najświeższego


def test_exercise_records_tie_keeps_first():
    plan = make_general_plan()
    logs = {
        "g01-A": {"entries": {0: {"kg": 30, "reps": 10}}},
        "g02-A": {"entries": {0: {"kg": 30, "reps": 10}}},
    }
    (record,) = p.exercise_records(s.build_season(plan, None, None), logs, plan)
    assert record.date == dt.date(2026, 11, 30)
