"""Coach (etap 5): fakty liczone w kodzie, kontrola tekstu modelu i endpointy."""

import datetime as dt
import uuid

import pytest

from app.ai.provider import ProviderUnavailable, RateLimited, Tier
from app.core import coach
from app.core.coach import (
    CoachInput,
    DayInput,
    Meet,
    Micro,
    RpeSet,
    SessionInput,
    day_facts,
    facts_for_model,
    numbers_in,
    parse_rpe,
    rpe_over,
    text_problems,
    week_facts,
)
from app.core.energy import TdeeEstimate
from app.core.season import LiftPoint, performed_date
from app.db.models import HealthSample, Nutrient
from tests.training_plan import make_plan

END = dt.date(2026, 11, 8)
GOALS = {"kcal": 2500.0, "protein_g": 160.0, "fiber_g": 30.0}


def ago(n: int) -> dt.date:
    return END - dt.timedelta(days=n)


def day(n: int, kcal: float = 2500, protein: float = 160, fiber: float = 30, goals=GOALS):
    totals = {"kcal": kcal, "protein_g": protein, "fiber_g": fiber}
    return DayInput(ago(n), 3 if kcal else 0, totals, goals)


def build(days=(), **extra) -> CoachInput:
    return CoachInput(end=END, days=list(days), **extra)


def by_key(facts):
    return {f.key: f for f in facts}


def test_parse_rpe():
    assert parse_rpe("8") == (8, 8)
    assert parse_rpe("8.5-9") == (8.5, 9)
    assert parse_rpe("8,5–9") == (8.5, 9)
    assert parse_rpe("lekko") is None and parse_rpe(None) is None
    assert parse_rpe("9-8") is None and parse_rpe("12") is None


def test_rpe_over_uses_planned_range():
    assert rpe_over(RpeSet("S", 8, 9, 9)) == 0
    assert rpe_over(RpeSet("S", 8, 9, 9.5)) == 0.5
    assert rpe_over(RpeSet("S", 8, 9, 7)) == -1


def test_performed_date_ignores_late_corrections():
    assert performed_date(END, ago(2)) == ago(2)
    assert performed_date(ago(20), END) == ago(20)
    assert performed_date(END, None) == END


def test_empty_input_gives_no_facts():
    empty = build([day(n, kcal=0) for n in range(28)])
    assert week_facts(empty) == [] and day_facts(empty) == []


def test_unlogged_days_do_not_lower_the_average():
    facts = by_key(week_facts(build([day(n) for n in range(4)] + [day(n, 0) for n in (4, 5, 6)])))
    assert facts["diet.logged"].text == "Dziennik: zapisane dni 4 z 7."
    assert "średnio 2500 przy celu 2500" in facts["diet.kcal"].text
    assert facts["diet.kcal"].kind == "info" and facts["diet.protein"].kind == "good"


def test_few_logged_days_do_not_warn_about_intake():
    facts = by_key(week_facts(build([day(0, kcal=1200, protein=50)])))
    assert facts["diet.logged"].kind == "warn"
    assert facts["diet.kcal"].kind == "info" and facts["diet.protein"].kind == "info"


def test_week_diet_warnings():
    days = [day(n, kcal=2000, protein=100, fiber=12) for n in range(7)]
    micros = [
        Micro("magnesium", "Magnez", 50, 0.1),
        Micro("iron", "Żelazo", 40, 0.1),
        Micro("iodine", "Jod", 5, 0.9),  # brak danych, nie niedobór
        Micro("sodium", "Sód", 10, 0.0),
        Micro("zinc", "Cynk", 95, 0.0),
    ]
    facts = by_key(week_facts(build(days, micros=micros)))
    assert facts["diet.kcal"].kind == "warn" and "20% poniżej" in facts["diet.kcal"].text
    assert "0 z 7" in facts["diet.protein"].text and facts["diet.protein"].kind == "warn"
    assert facts["diet.fiber"].kind == "warn"
    assert facts["diet.micros"].text == "Najniższe pokrycie normy: Żelazo 40%, Magnez 50%."


def session(n, *, rpe=(), status="done", title="Przysiad", planned=None, performed=True):
    when = ago(n)
    return SessionInput(title, planned or when, when if performed else None, status, list(rpe))


def test_training_days_compared_with_rest_days():
    days = [day(n, kcal=2200 if n in (0, 2, 4) else 2700) for n in range(7)]
    data = build(days, sessions=[session(n) for n in (0, 2, 4)])
    fact = by_key(week_facts(data))["link.training_vs_rest"]
    assert fact.kind == "warn" and "500 kcal mniej" in fact.text
    flat = build([day(n) for n in range(7)], sessions=[session(n) for n in (0, 2, 4)])
    assert "link.training_vs_rest" not in by_key(week_facts(flat))


def test_hard_sessions_after_low_food():
    hard, easy = RpeSet("S", 8, 8, 9), RpeSet("S", 8, 8, 8)
    low_days, ok_days = (3, 9, 15), (6, 12, 18)
    days = [day(n, kcal=2000 if n - 1 in low_days else 2600) for n in range(28)]
    sessions = [session(n, rpe=[hard]) for n in low_days]
    sessions += [session(n, rpe=[easy]) for n in ok_days]
    fact = by_key(week_facts(build(days, sessions=sessions)))["link.rpe_food"]
    assert "600 kcal mniej" in fact.text and "nie dowód" in fact.text
    fewer = by_key(week_facts(build(days, sessions=sessions[1:])))
    assert "link.rpe_food" not in fewer  # za mało sesji w grupie


def test_training_week_sessions_rpe_and_e1rm():
    over = [RpeSet("S", 7, 8, 9)] * 3
    sessions = [
        session(1, rpe=over),
        session(3, status="none", performed=False),
        SessionInput("Przyszła", END + dt.timedelta(days=1), None, "none"),
    ]
    points = [
        LiftPoint(ago(1), "S", 160, 8, 174.4, 1, "t01", "single"),
        LiftPoint(ago(14), "S", 155, 8, 170, 1, "t01", "single"),
        LiftPoint(ago(60), "S", 180, 8, 200, 1, "t01", "single"),  # poza oknem
    ]
    facts = by_key(week_facts(build([], sessions=sessions, points=points)))
    assert facts["training.sessions"].text == "Sesje z planu: zrobione 1 z 2."
    assert facts["training.sessions"].kind == "warn"
    assert facts["training.rpe"].kind == "warn" and "o 1 wyżej" in facts["training.rpe"].text
    assert "175 kg, o 5 kg więcej" in facts["training.e1rm.S"].text
    assert facts["training.e1rm.S"].kind == "good"


def test_weight_trend_pace_and_tdee():
    weights = {ago(n): 80 - (14 - n) * 0.1 for n in range(15)}
    tdee = TdeeEstimate(2683, 2500, -1.0, 14, 14)
    facts = by_key(week_facts(build([], weights=weights, tdee=tdee, pace_kg_week=0.0)))
    trend = facts["weight.trend"]
    assert trend.health and trend.kind == "warn" and "przy celu 0 kg" in trend.text
    assert "ok. 2680 kcal" in facts["weight.tdee"].text and facts["weight.tdee"].health
    on_pace = by_key(week_facts(build([], weights=weights, pace_kg_week=-0.5)))
    assert on_pace["weight.trend"].kind == "good"


def test_old_or_sparse_weight_is_silent():
    assert week_facts(build([], weights={ago(n): 80.0 for n in range(10, 30)})) == []
    assert week_facts(build([], weights={ago(0): 80.0, ago(14): 81.0})) == []


def test_meet_weight_warning_and_limit():
    weights = {ago(0): 76.0}
    far = Meet(END + dt.timedelta(days=28), 74)
    text = by_key(week_facts(build([], weights=weights, meet=far)))["weight.meet"].text
    assert "2 kg powyżej limitu 74 kg" in text and "0,5 kg na tydzień" in text
    assert "szybciej niż" not in text
    soon = Meet(END + dt.timedelta(days=14), 74)
    text = by_key(week_facts(build([], weights=weights, meet=soon)))["weight.meet"].text
    assert "1 kg na tydzień. To szybciej niż 1% masy ciała" in text
    near = Meet(END + dt.timedelta(days=6), 74)
    text = by_key(week_facts(build([], weights=weights, meet=near)))["weight.meet"].text
    assert "wyższej kategorii" in text
    for meet in (Meet(END + dt.timedelta(days=90), 74), Meet(far.date, 77), Meet(END, 74)):
        assert week_facts(build([], weights=weights, meet=meet)) == []


def test_day_facts():
    sessions = [session(0, rpe=[RpeSet("S", 8, 8, 8)])]
    facts = by_key(day_facts(build([day(0, kcal=2400, protein=120)], sessions=sessions)))
    assert "2400 przy celu 2500, czyli 100 kcal poniżej" in facts["diet.kcal"].text
    assert facts["diet.protein"].kind == "warn"
    assert facts["training.session"].text == "Sesja „Przysiad”: zrobiona."
    assert facts["training.rpe"].kind == "good"
    missed = [session(0, status="none", performed=False)]
    assert "bez wpisów" in by_key(day_facts(build([], sessions=missed)))["training.session"].text


def test_numbers_in_text():
    assert numbers_in("e1RM 172,5 kg, witamina B12, 2 700 kcal i 40%") == {172.5, 2700, 40}


def test_text_problems():
    facts = [coach.Fact("a", "diet", "info", "Kalorie: średnio 2350 przy celu 2500.")]
    assert text_problems(["Jesz 2 350 kcal, cel 2500."], facts) == []
    assert text_problems(["Brakuje 150 kcal."], facts) == ["liczba 150 nie występuje w faktach"]
    assert text_problems(["Spróbuj sauny."], facts) == ["temat spoza zakresu: saun"]


def test_health_facts_need_consent():
    facts = [
        coach.Fact("a", "diet", "info", "x"),
        coach.Fact("b", "weight", "info", "y", health=True),
    ]
    assert [f.key for f in facts_for_model(facts, False)] == ["a"]
    assert [f.key for f in facts_for_model(facts, True)] == ["a", "b"]


# ---------------------------------------------------------------- API

GOOD = {
    "headline": "Jesz poniżej celu.",
    "observations": [{"area": "diet", "text": "Kalorie są za nisko."}],
    "next_steps": ["Dodaj posiłek po treningu."],
}


def log_food(client, when: dt.date, name="Sekretny produkt"):
    body = {
        "date": when.isoformat(),
        "meal_slot": "lunch",
        "food_name": name,
        "amount": 100,
        "unit": "g",
        "source": "text",
        "estimate": {
            "name": name,
            "per_100": {"kcal": 500, "protein_g": 20, "fat_g": 10, "carbs_g": 60},
        },
    }
    response = client.put(f"/api/diary/entries/{uuid.uuid4()}", json=body)
    assert response.status_code == 200, response.text


@pytest.fixture
def ready(logged_in, db_factory):
    """Cele, dziennik z trzech dni, plan z jednym treningiem i waga."""
    logged_in.put("/api/targets/2026-10-01", json={"goals": {"kcal": 2500, "protein_g": 160}})
    for n in range(3):
        log_food(logged_in, dt.date(2026, 10, 26) + dt.timedelta(days=n))
    logs = {
        "t01-D1": {
            "e": {"0": {"kg": 160, "rpe": 8, "done": True}},
            "gym": "Tajna siłownia",
            "bw": 78.4,
            "note": "Prywatna notatka.",
            "at": "2026-10-26T18:30:00.000Z",
        }
    }
    response = logged_in.put("/api/training/plan", json={"plan": make_plan(), "logs": logs})
    assert response.status_code == 200
    with db_factory() as db:
        for n in range(20):
            db.add(
                HealthSample(
                    user_id=1,
                    type="weight",
                    starts_at=dt.datetime(2026, 10, 9, 6, tzinfo=dt.UTC) + dt.timedelta(days=n),
                    source="OKOK",
                    value=78.0 - n * 0.05,
                    unit="kg",
                )
            )
        db.commit()
    return logged_in


WEEK = "/api/coach/week/2026-10-28"


def test_requires_login(client):
    assert client.get(WEEK).status_code == 401


def test_without_any_data(logged_in, label_ai):
    body = logged_in.get(WEEK).json()
    assert body["facts"] == [] and body["note"] is None and body["share_health"] is False
    assert logged_in.post(WEEK).status_code == 422
    assert label_ai.calls == []


def test_facts_do_not_call_the_model(ready, label_ai):
    body = ready.get(WEEK).json()
    keys = {f["key"] for f in body["facts"]}
    assert {"diet.logged", "diet.kcal", "training.sessions", "weight.trend"} <= keys
    assert label_ai.calls == []
    # 160 kg × 1 na RPE 8 to najlepszy e1RM tygodnia.
    assert any(f["key"] == "training.e1rm.S" for f in body["facts"])


def test_day_scope(ready):
    facts = {f["key"]: f["text"] for f in ready.get("/api/coach/day/2026-10-26").json()["facts"]}
    assert "500 przy celu 2500" in facts["diet.kcal"]
    assert facts["training.session"] == "Sesja „Przysiad”: zrobiona częściowo."


def test_comment_is_saved_and_replaced(ready, label_ai):
    label_ai.outcomes = [GOOD]
    note = ready.post(WEEK).json()["note"]
    assert note["headline"] == "Jesz poniżej celu." and note["stale"] is False
    assert ready.get(WEEK).json()["note"]["next_steps"] == ["Dodaj posiłek po treningu."]
    label_ai.outcomes = [{**GOOD, "headline": "Nowy wniosek."}]
    ready.post(WEEK)
    assert ready.get(WEEK).json()["note"]["headline"] == "Nowy wniosek."
    usage = ready.get("/api/ai/usage").json()
    assert [t["runs"] for t in usage["by_task"] if t["task"] == "week_review"] == [2]


def test_private_texts_and_health_stay_home(ready, label_ai):
    label_ai.outcomes = [GOOD, GOOD]
    ready.post(WEEK)
    prompt = label_ai.calls[-1]["prompt"]
    for secret in ("Sekretny produkt", "Prywatna notatka", "Tajna siłownia", "Trend masy", "78"):
        assert secret not in prompt
    assert ready.put("/api/coach/settings", json={"share_health": True}).status_code == 204
    body = ready.get(WEEK).json()
    assert body["share_health"] is True and body["note"]["stale"] is True
    ready.post(WEEK)
    assert "Trend masy ciała" in label_ai.calls[-1]["prompt"]


def test_new_data_marks_the_note_stale(ready, label_ai):
    label_ai.outcomes = [GOOD]
    ready.post(WEEK)
    log_food(ready, dt.date(2026, 10, 25))
    assert ready.get(WEEK).json()["note"]["stale"] is True


def test_invented_number_is_retried_with_the_reason(ready, label_ai):
    label_ai.outcomes = [{**GOOD, "headline": "Zjedz 3333 kcal."}, GOOD]
    assert ready.post(WEEK).json()["note"]["headline"] == "Jesz poniżej celu."
    assert "liczba 3333 nie występuje w faktach" in label_ai.calls[1]["prompt"]


def test_invented_number_twice_is_an_error(ready, label_ai):
    bad = {**GOOD, "next_steps": ["Wypij 7777 ml wody."]}
    label_ai.outcomes = [bad, bad]
    assert ready.post(WEEK).status_code == 502
    assert ready.get(WEEK).json()["note"] is None
    assert ready.get("/api/ai/usage").json()["runs"] == 2


def test_rate_limit_keeps_the_old_note(ready, label_ai):
    label_ai.outcomes = [GOOD]
    ready.post(WEEK)
    label_ai.outcomes = [RateLimited(), RateLimited()]  # oba modele Gemini
    assert ready.post(WEEK).status_code == 429
    assert ready.get(WEEK).json()["note"]["headline"] == "Jesz poniżej celu."


def test_micros_reach_the_week_facts(ready, db_factory):
    with db_factory() as db:
        assert db.get(Nutrient, "calcium") is not None
    # Trzy dni to za mało na wnioski o witaminach.
    assert "diet.micros" not in {f["key"] for f in ready.get(WEEK).json()["facts"]}


def test_second_gemini_model_is_the_fallback(ready, label_ai):
    label_ai.outcomes = [GOOD]
    claude_missing = ready.post(WEEK)  # bez klucza Claude pierwszy jest tani Gemini
    assert claude_missing.status_code == 200
    assert label_ai.calls[-1]["tier"] == Tier.CHEAP
    label_ai.outcomes = [ProviderUnavailable("ReadTimeout"), GOOD]
    assert ready.post(WEEK).status_code == 200
    assert label_ai.calls[-1]["tier"] == Tier.MID


def test_settings_for_the_profile_screen(logged_in):
    url = "/api/coach/settings"
    assert logged_in.get(url).json() == {"share_health": False}
    for value in (True, True, False):
        assert logged_in.put(url, json={"share_health": value}).status_code == 204
        assert logged_in.get(url).json() == {"share_health": value}


def test_settings_require_login(client):
    assert client.get("/api/coach/settings").status_code == 401


# ---------------------------------------------------------------- zdrowie: kroki i regeneracja


def steps_days(first: int, last: int, value: int) -> dict[dt.date, int]:
    """Kroki z dni `ago(first)` … `ago(last)` (first >= last)."""
    return {ago(n): value for n in range(last, first + 1)}


def test_steps_week_compared_with_the_week_before():
    facts = by_key(week_facts(build(steps={**steps_days(6, 0, 5600), **steps_days(13, 7, 7100)})))
    fact = facts["health.steps"]
    assert fact.area == "health" and fact.health and fact.kind == "warn"
    assert fact.text == (
        "Kroki: średnio 5600 dziennie z 7 dni, o 1500 mniej niż tydzień wcześniej (7100)."
    )
    similar = week_facts(build(steps={**steps_days(6, 0, 7000), **steps_days(13, 7, 7100)}))
    assert by_key(similar)["health.steps"].kind == "info"
    assert "podobnie jak tydzień wcześniej" in by_key(similar)["health.steps"].text
    more = week_facts(build(steps={**steps_days(6, 0, 9000), **steps_days(13, 7, 7000)}))
    assert by_key(more)["health.steps"].kind == "good"


def test_few_step_days_are_silent():
    assert "health.steps" not in by_key(week_facts(build(steps=steps_days(2, 0, 9000))))
    only_this_week = by_key(week_facts(build(steps=steps_days(4, 0, 9000))))["health.steps"]
    assert only_this_week.text == "Kroki: średnio 9000 dziennie z 5 dni."


def test_steps_of_one_day_against_the_average():
    facts = by_key(day_facts(build(steps={**steps_days(10, 1, 6000), END: 11588})))
    assert facts["health.steps"].text == "Kroki: 11588, przy średniej 6000 z 10 dni przed nim."
    assert "health.steps" not in by_key(day_facts(build(steps=steps_days(10, 1, 6000))))


def nights(first: int, last: int, value: float) -> dict[dt.date, float]:
    return {ago(n): value for n in range(last, first + 1)}


def test_recovery_of_one_morning():
    sleep = {**nights(28, 1, 450), END: 300}
    hrv = {ago(n): 60.0 + 2 * (n % 2) for n in range(1, 29)} | {END: 61}
    fact = by_key(day_facts(build(sleep=sleep, hrv=hrv)))["health.recovery"]
    assert fact.kind == "warn" and fact.health
    assert fact.text == (
        "Regeneracja rano: jeden pomiar z nocy odbiega od normy: "
        "sen 5 h 00 min (zwykle 7 h 30 min, odbiega), HRV 61 ms (zwykle 61 ms)."
    )
    assert "health.recovery" not in by_key(day_facts(build(sleep=nights(5, 0, 450))))


def test_recovery_of_the_week():
    sleep = {**nights(40, 7, 450), **nights(6, 2, 455), **nights(1, 0, 300)}
    facts = by_key(week_facts(build(sleep=sleep)))
    assert facts["health.sleep"].text == "Sen: średnio 6 h 51 min z 7 nocy."
    assert facts["health.recovery"].text == (
        "Regeneracja: 2 z 7 poranków z pomiarem odbiegającym od normy."
    )
    assert facts["health.recovery"].kind == "info"
    calm = by_key(week_facts(build(sleep={**nights(40, 7, 450), **nights(6, 0, 455)})))
    assert calm["health.recovery"].text == "Regeneracja: wszystkie 7 poranków z pomiarami w normie."
    assert calm["health.recovery"].kind == "good"
    # Trzy poranki z oceną: HRV ma średnią z 28 dni, więc przerwa 4 nocy jej nie psuje.
    hrv = {ago(n): 60.0 + 2 * (n % 2) for n in range(7, 41)} | nights(2, 0, 61)
    three = by_key(week_facts(build(hrv=hrv)))
    assert three["health.recovery"].text == "Regeneracja: wszystkie 3 poranki z pomiarami w normie."


HEALTH_WEEK = "/api/coach/week/2026-12-06"


def test_coach_sees_steps_from_apple_health(logged_in, label_ai, db_factory, monkeypatch):
    monkeypatch.setattr("app.api.coach._today", lambda zone: dt.date(2026, 12, 6))
    with db_factory() as db:
        for n in range(14):
            db.add(
                HealthSample(
                    user_id=1,
                    type="steps",
                    starts_at=dt.datetime(2026, 11, 23, tzinfo=dt.UTC) + dt.timedelta(days=n),
                    source="health_day",
                    value=7000 if n < 7 else 5000,
                    unit="count",
                )
            )
        db.add(  # dzisiaj: dzień trwa i się nie liczy
            HealthSample(
                user_id=1,
                type="steps",
                starts_at=dt.datetime(2026, 12, 6, 9, tzinfo=dt.UTC),
                source="health_day",
                value=300,
            )
        )
        db.commit()
    facts = {f["key"]: f for f in logged_in.get(HEALTH_WEEK).json()["facts"]}
    assert facts["health.steps"]["text"] == (
        "Kroki: średnio 5000 dziennie z 6 dni, o 2000 mniej niż tydzień wcześniej (7000)."
    )
    assert facts["health.steps"]["health"] is True
    # Bez zgody kroki nie idą do modelu, a sam fakt kroków nie wystarcza do komentarza.
    assert logged_in.post(HEALTH_WEEK).status_code == 422
    logged_in.put("/api/coach/settings", json={"share_health": True})
    label_ai.outcomes = [{**GOOD, "observations": [{"area": "health", "text": "Mniej ruchu."}]}]
    note = logged_in.post(HEALTH_WEEK).json()["note"]
    assert note["observations"][0]["area"] == "health"
    assert (
        "[kroki, regeneracja i pomiary z opaski] Kroki: średnio 5000"
        in label_ai.calls[-1]["prompt"]
    )


# ---------- płyny i kofeina (11.12.2026) ----------


def trained(*days: int) -> list[SessionInput]:
    return [SessionInput(f"D{n}", ago(n), ago(n), "done") for n in days]


def test_fluids_of_the_week_and_training_days():
    goals = {ago(n): 3500.0 if n in (1, 3, 5) else 3000.0 for n in range(7)}
    fluids = {ago(n): 2800.0 if n in (1, 3, 5) else 2900.0 for n in range(7)}
    facts = by_key(week_facts(build(fluids=fluids, fluid_goals=goals, sessions=trained(1, 3, 5))))
    assert facts["diet.fluids"].text == (
        "Płyny: średnio 2,9 l dziennie z 7 dni z wpisanymi napojami, przy celu średnio 3,2 l; "
        "cel osiągnięty w 4 z 7 dni."
    )
    assert facts["diet.fluids"].kind == "warn" and facts["diet.fluids"].health is False
    assert facts["link.fluids_training"].text == (
        "W dni treningowe (3) pijesz średnio 0,7 l poniżej celu, "
        "w dni wolne (4) 0,1 l poniżej celu."
    )
    assert facts["link.fluids_training"].kind == "warn"
    # Te same dni bez treningów: porównania grup nie ma.
    alone = by_key(week_facts(build(fluids=fluids, fluid_goals=goals)))
    assert "link.fluids_training" not in alone
    # Oba rodzaje dni blisko celu: nie ma o czym mówić.
    near = {d: goals[d] - 100 for d in goals}
    calm = by_key(week_facts(build(fluids=near, fluid_goals=goals, sessions=trained(1, 3, 5))))
    assert calm["diet.fluids"].kind == "good" and "link.fluids_training" not in calm


def test_fluids_need_drinks_and_a_goal():
    goals = {ago(n): 3000.0 for n in range(7)}
    three = {ago(n): 2000.0 for n in range(3)}
    assert "diet.fluids" not in by_key(week_facts(build(fluids=three, fluid_goals=goals)))
    # Tydzień startowy: dni bez celu (zasada 9) nie dają faktów o płynach.
    week = {ago(n): 2000.0 for n in range(7)}
    meet = {d: g for d, g in goals.items() if d < ago(3)}
    assert "diet.fluids" not in by_key(week_facts(build(fluids=week, fluid_goals=meet)))
    assert "diet.fluids" not in by_key(day_facts(build(fluids=week, fluid_goals=meet)))


def test_fluids_and_caffeine_of_one_day():
    data = build(
        fluids={END: 1800.0},
        fluid_goals={END: 2900.0},
        caffeine={END: coach.CaffeineInput(260, dt.time(16, 10))},
    )
    facts = by_key(day_facts(data))
    assert facts["diet.fluids"].text == "Płyny: 1,8 l przy celu 2,9 l."
    assert facts["diet.fluids"].kind == "warn"
    assert facts["diet.caffeine"].text == "Kofeina: 260 mg, ostatnia o 16:10."
    assert facts["diet.caffeine"].kind == "warn"  # po 15:00
    early = by_key(day_facts(build(caffeine={END: coach.CaffeineInput(120, dt.time(8, 5))})))
    assert early["diet.caffeine"].text == "Kofeina: 120 mg, ostatnia o 8:05."
    assert early["diet.caffeine"].kind == "info"
    over = by_key(day_facts(build(caffeine={END: coach.CaffeineInput(450, None)})))
    assert over["diet.caffeine"].text == "Kofeina: 450 mg, powyżej 400 mg."


def test_caffeine_of_the_week():
    caffeine = {
        ago(0): coach.CaffeineInput(200, dt.time(9, 0)),
        ago(1): coach.CaffeineInput(450, dt.time(18, 30)),
        ago(2): coach.CaffeineInput(160, dt.time(15, 0)),
        ago(9): coach.CaffeineInput(500, dt.time(22, 0)),  # tydzień wcześniej
    }
    fact = by_key(week_facts(build(caffeine=caffeine)))["diet.caffeine"]
    assert fact.text == (
        "Kofeina w 3 z 7 dni: średnio 270 mg w dniu z kofeiną, najwięcej 450 mg. "
        "Po 15:00: 2 razy, najpóźniej o 18:30. Powyżej 400 mg: 1 raz."
    )
    assert fact.kind == "warn"


def late_and_early(late_sleep: float, early_sleep: float, late_days=(1, 3, 5), early=(2, 4, 6)):
    """Kofeina o 17:30 albo o 9:00 i sen nocy po tym dniu (poranek dzień później)."""
    caffeine = {ago(n): coach.CaffeineInput(150, dt.time(17, 30)) for n in late_days}
    caffeine |= {ago(n): coach.CaffeineInput(150, dt.time(9, 0)) for n in early}
    sleep = {ago(n - 1): late_sleep for n in late_days} | {ago(n - 1): early_sleep for n in early}
    return caffeine, sleep


def test_late_caffeine_and_shorter_sleep():
    caffeine, sleep = late_and_early(375, 420)
    fact = by_key(week_facts(build(caffeine=caffeine, sleep=sleep)))["link.caffeine_sleep"]
    assert fact.text == (
        "W tym tygodniu kofeina po 15:00: 3 razy. Z ostatnich 28 dni: w noce po dniach "
        "z kofeiną po 15:00 (3) spałeś średnio o 45 min krócej niż po pozostałych (3): "
        "6 h 15 min i 7 h 00 min. To zbieżność, nie dowód przyczyny."
    )
    assert fact.kind == "warn" and fact.health is True
    # Sen ten sam: informacja bez ostrzeżenia.
    caffeine, sleep = late_and_early(420, 430)
    calm = by_key(week_facts(build(caffeine=caffeine, sleep=sleep)))["link.caffeine_sleep"]
    assert "spałeś podobnie długo jak po pozostałych" in calm.text and calm.kind == "info"
    # Późna kofeina tylko w starszych tygodniach.
    caffeine, sleep = late_and_early(375, 420, late_days=(8, 10, 12))
    old = by_key(week_facts(build(caffeine=caffeine, sleep=sleep)))["link.caffeine_sleep"]
    assert old.text.startswith("W tym tygodniu bez kofeiny po 15:00. Z ostatnich 28 dni")


def test_caffeine_and_sleep_need_known_days():
    caffeine, sleep = late_and_early(375, 420, early=(2, 4))
    # Dwa dni bez kofeiny: za mało w grupie...
    assert "link.caffeine_sleep" not in by_key(week_facts(build(caffeine=caffeine, sleep=sleep)))
    # ...a dzień bez kofeiny liczy się dopiero, gdy jest w dzienniku.
    sleep[ago(5)] = 420.0  # noc po dniu ago(6)
    assert "link.caffeine_sleep" not in by_key(week_facts(build(caffeine=caffeine, sleep=sleep)))
    logged = build([day(6)], caffeine=caffeine, sleep=sleep)
    assert (
        "(3) spałeś średnio o 45 min krócej"
        in by_key(week_facts(logged))["link.caffeine_sleep"].text
    )
    # Kofeina bez godziny (kawa dopisana później) nie trafia do żadnej grupy.
    caffeine[ago(6)] = coach.CaffeineInput(100, None)
    unknown = build([day(6)], caffeine=caffeine, sleep=sleep)
    assert "link.caffeine_sleep" not in by_key(week_facts(unknown))


FLUIDS_WEEK = "/api/coach/week/2026-11-20"


def test_coach_sees_fluids_and_caffeine(logged_in, db_factory):
    drink = {"name": "Sok", "unit": "ml", "per_100": {"kcal": 40, "carbs_g": 10}}
    food = logged_in.put(f"/api/foods/custom/{uuid.uuid4()}", json=drink).json()
    for day_ in ("2026-11-14", "2026-11-17"):
        assert logged_in.put(f"/api/weight/{day_}", json={"kg": 75}).status_code == 204
    for n in range(17, 21):
        body = {
            "date": f"2026-11-{n}",
            "meal_slot": "drinks",
            "food_id": food["id"],
            "amount": 2000,
        }
        assert logged_in.put(f"/api/diary/entries/{uuid.uuid4()}", json=body).status_code == 200
    with db_factory() as db:
        for n in range(14, 20):
            late = n < 17
            body = {
                "date": f"2026-11-{n}",
                "taken_at": f"2026-11-{n}T{'17:30' if late else '09:00'}:00+01:00",
                "mg": 150,
            }
            assert (
                logged_in.put(f"/api/diary/caffeine/{uuid.uuid4()}", json=body).status_code == 200
            )
            start = dt.datetime(2026, 11, n, 22, tzinfo=dt.UTC)  # 23:00 w Warszawie
            minutes = 360 if late else 450
            db.add(
                HealthSample(
                    user_id=1,
                    type="sleep",
                    starts_at=start,
                    ends_at=start + dt.timedelta(minutes=minutes),
                    source="Zepp",
                    label="asleep",
                )
            )
        db.commit()
    facts = {f["key"]: f for f in logged_in.get(FLUIDS_WEEK).json()["facts"]}
    assert facts["diet.fluids"]["text"] == (
        "Płyny: średnio 2 l dziennie z 4 dni z wpisanymi napojami, przy celu średnio 2,6 l; "
        "cel osiągnięty w 0 z 4 dni."
    )
    assert facts["diet.caffeine"]["text"].startswith("Kofeina w 6 z 7 dni: średnio 150 mg")
    assert facts["link.caffeine_sleep"]["text"].startswith(
        "W tym tygodniu kofeina po 15:00: 3 razy. Z ostatnich 28 dni: w noce po dniach "
        "z kofeiną po 15:00 (3) spałeś średnio o 1 h 30 min krócej niż po pozostałych (3)"
    )
    assert facts["link.caffeine_sleep"]["health"] is True
    day_ = {f["key"]: f["text"] for f in logged_in.get("/api/coach/day/2026-11-16").json()["facts"]}
    assert day_["diet.caffeine"] == "Kofeina: 150 mg, ostatnia o 17:30."
