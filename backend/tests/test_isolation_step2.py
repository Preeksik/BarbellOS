"""Izolacja kont (etap 8, krok 2): trening, zdrowie, waga, Coach i licznik AI.

Dwa zalogowane konta na jednej bazie (`owner` i `friend` w `conftest.py`). Dieta, profil
i produkty: `test_isolation_step3.py`. Migracja 0027 jest w `test_migrations.py`.
"""

import datetime as dt
import json
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select, text

from app.ai.provider import ProviderUnavailable
from app.api.deps import get_fdc_client
from app.api.training import Loaded
from app.db.models import (
    AiRun,
    AppUser,
    BodyWeight,
    CaffeineDose,
    CoachNote,
    CoachSettings,
    HealthSample,
    MealEntry,
    MeetWeek,
    MeetWeekCheck,
    Plan,
    PlanSettings,
    SessionLog,
    SessionMove,
    SetLog,
    TechniqueResult,
    TrainingSettings,
)
from app.services import generic_search
from app.tools.seed import seed_plan
from tests.conftest import INGEST_TOKEN
from tests.test_ai_meals import estimate, item
from tests.test_coach import GOOD, log_food
from tests.test_generic_search import GenericFdc
from tests.test_label import JPEG
from tests.test_technique import analyzed, save
from tests.test_training_builder_api import ANSWERS, commit, preview
from tests.training_plan import make_general_plan, make_plan

OWNER, FRIEND = 1, 2
TODAY = "2026-10-28"
IMAGE = {"content": JPEG, "headers": {"Content-Type": "image/jpeg"}}


def put_plan(client, plan: dict, **extra) -> int:
    response = client.put("/api/training/plan", json={"plan": plan, **extra})
    assert response.status_code == 200, response.text
    return response.json()["plan_id"]


def entry(client, key="t01-D1", index=0, **body) -> int:
    return client.put(f"/api/training/sessions/{key}/entries/{index}", json=body).status_code


def plans(client) -> list[dict]:
    return client.get("/api/training/plans").json()["plans"]


def rows(db_factory, model) -> list[dict]:
    """Cała tabela jako słowniki: porównanie przed i po próbie cudzego konta."""
    with db_factory() as db:
        out = [
            {c.name: getattr(row, c.name) for c in model.__table__.columns}
            for row in db.scalars(select(model))
        ]
    return sorted(out, key=lambda r: json.dumps(r, default=str, sort_keys=True))


def owned(db_factory, model, user_id: int) -> list[dict]:
    return [r for r in rows(db_factory, model) if r["user_id"] == user_id]


TRAINING_TABLES = (Plan, PlanSettings, SessionLog, SessionMove, SetLog, TechniqueResult)


@pytest.fixture
def trained(owner) -> dict:
    """Plan właściciela z wpisem, sesją, przełożeniem, TM, zawodami, analizą wideo i siłownią."""
    plan_id = put_plan(owner, make_plan())
    assert entry(owner, kg=150, rpe=8, done=True) == 204
    session = {"gym": "Tajna siłownia", "bodyweight": 78.4, "note": "sekret"}
    assert owner.put("/api/training/sessions/t01-D1", json=session).status_code == 204
    moved = owner.put("/api/training/sessions/t02-D1/date", json={"date": "2026-11-04"})
    assert moved.status_code == 204, moved.text
    equipment = {"track_gym": True, "plates_25": False, "collars": True}
    assert owner.put("/api/training/equipment", json=equipment).status_code == 204
    result_id, response = save(owner, analyzed(owner))
    assert response.status_code == 204, response.text
    return {"plan_id": plan_id, "result_id": result_id}


# ====================================================================== trening


def test_friend_without_plan_sees_nothing_of_the_owner(owner, friend, trained):
    season = friend.get("/api/training/season", params={"today": TODAY}).json()
    assert season["plan_name"] is None and season["weeks"] == []
    assert plans(friend) == []
    equipment = friend.get("/api/training/equipment").json()
    assert (equipment["has_plan"], equipment["plan_name"]) == (False, None)
    assert (equipment["track_gym"], equipment["plates_25"]) == (False, True)
    for path in ("week/0", "maxes", "start", "rules", f"progress?today={TODAY}"):
        assert friend.get(f"/api/training/{path}").status_code == 404, path
    assert friend.get("/api/technique/results").status_code == 404
    assert entry(friend, kg=999, done=True) == 404
    assert friend.put("/api/training/sessions/t01-D1", json={"note": "x"}).status_code == 404
    moved = friend.put("/api/training/sessions/t01-D1/date", json={"date": "2026-10-27"})
    assert moved.status_code == 404
    assert friend.put("/api/training/tm/1", json={"S": 300}).status_code == 404
    assert (
        friend.put("/api/training/meet", json={"date": "2026-12-01", "today": TODAY}).status_code
        == 404
    )


def test_same_plan_on_both_accounts_has_separate_logs(owner, friend, trained, db_factory):
    """Ten sam plik, te same klucze sesji i ta sama nazwa: dwa osobne plany i dzienniki."""
    before = {model: rows(db_factory, model) for model in TRAINING_TABLES}
    mine = put_plan(friend, make_plan())
    assert mine != trained["plan_id"]

    week = friend.get("/api/training/week/0").json()
    exercises = week["sessions"][0]["exercises"]
    assert exercises[0]["entry"] is None or exercises[0]["entry"]["kg"] is None
    assert exercises[1]["video"] is None
    assert week["gyms"] == [] and week["track_gym"] is False
    assert friend.get("/api/technique/results").json() == []
    assert "Tajna" not in json.dumps(week) and "sekret" not in json.dumps(week)
    moved = {s["key"]: s["date"] for s in friend.get("/api/training/week/1").json()["sessions"]}
    assert moved["t02-D1"] == "2026-11-03"  # bez przełożenia właściciela

    assert entry(friend, kg=60, done=True) == 204
    note = {"gym": "Inna", "note": "moje"}
    assert friend.put("/api/training/sessions/t01-D1", json=note).status_code == 204
    assert friend.put("/api/training/equipment", json={"collars": False}).status_code == 204
    for model in TRAINING_TABLES:  # u właściciela nic się nie zmieniło
        key = "id" if model is Plan else "plan_id"
        kept = [r for r in rows(db_factory, model) if r[key] == trained["plan_id"]]
        assert kept == before[model], model.__tablename__
    week = owner.get("/api/training/week/0").json()
    assert week["sessions"][0]["exercises"][0]["entry"]["kg"] == 150
    assert week["gyms"] == ["Tajna siłownia"] and week["track_gym"] is True


def test_track_gym_is_per_account(owner, friend, trained, db_factory):
    assert friend.put("/api/training/equipment", json={"track_gym": True}).status_code == 204
    assert friend.put("/api/training/equipment", json={"track_gym": False}).status_code == 204
    assert owner.get("/api/training/equipment").json()["track_gym"] is True
    assert friend.get("/api/training/equipment").json()["track_gym"] is False
    assert {r["user_id"]: r["track_gym"] for r in rows(db_factory, TrainingSettings)} == {
        OWNER: True,
        FRIEND: False,
    }


def test_switching_and_archiving_touch_only_own_plans(owner, friend, trained):
    owner_other = put_plan(owner, make_general_plan())
    owner_plans = plans(owner)
    assert [p["is_active"] for p in owner_plans] == [True, False]

    first = put_plan(friend, make_plan())
    second = put_plan(friend, make_general_plan())
    assert plans(owner) == owner_plans  # import drugiego konta nie wyłącza planu właściciela
    assert friend.put(f"/api/training/plans/{first}/activate").status_code == 204
    assert plans(owner) == owner_plans
    assert friend.delete(f"/api/training/plans/{first}").status_code == 204
    assert [(p["id"], p["is_active"]) for p in plans(friend)] == [(second, True)]
    assert friend.delete(f"/api/training/plans/{second}").status_code == 204
    # Następcą zarchiwizowanego planu nie zostaje plan innego konta.
    assert plans(friend) == []
    assert friend.get("/api/training/season", params={"today": TODAY}).json()["plan_name"] is None
    assert plans(owner) == owner_plans

    # I odwrotnie: przełączenie u właściciela nie rusza planów drugiego konta.
    third = put_plan(friend, make_plan())
    assert owner.delete(f"/api/training/plans/{owner_other}").status_code == 204
    assert [(p["id"], p["is_active"]) for p in plans(friend)] == [(third, True)]
    assert [(p["id"], p["is_active"]) for p in plans(owner)] == [(trained["plan_id"], True)]


def test_archiving_never_activates_a_foreign_plan(owner, friend, trained, db_factory):
    """Najnowszy niezarchiwizowany plan w bazie jest cudzy i nieaktywny: tak ma zostać."""
    mine = put_plan(friend, make_plan())
    newest = put_plan(owner, make_general_plan())
    assert owner.put(f"/api/training/plans/{trained['plan_id']}/activate").status_code == 204
    before = owned(db_factory, Plan, OWNER)
    assert {p["id"]: p["is_active"] for p in before} == {trained["plan_id"]: True, newest: False}
    assert friend.delete(f"/api/training/plans/{mine}").status_code == 204
    assert owned(db_factory, Plan, OWNER) == before


def test_loaded_refuses_a_foreign_plan(owner, friend, trained, db_factory):
    """Druga linia obrony: cudzy plan podany wprost też kończy się 404."""
    with db_factory() as db:
        plan = db.get(Plan, trained["plan_id"])
        assert Loaded(db, OWNER, plan).plan_row is plan
        with pytest.raises(HTTPException) as error:
            Loaded(db, FRIEND, plan)
    assert error.value.status_code == 404


def test_foreign_plan_id_is_404_and_untouched(owner, friend, trained, db_factory):
    archived = put_plan(owner, make_general_plan())
    assert owner.delete(f"/api/training/plans/{archived}").status_code == 204
    put_plan(friend, make_plan())
    before = rows(db_factory, Plan)
    for plan_id in (trained["plan_id"], archived, 9999):
        for method, path in (
            ("PUT", f"/api/training/plans/{plan_id}/activate"),
            ("DELETE", f"/api/training/plans/{plan_id}"),
        ):
            response = friend.request(method, path)
            assert response.status_code == 404, path
            assert response.json()["detail"] == "Nie ma takiego planu."  # nie zdradza, że istnieje
    assert rows(db_factory, Plan) == before


def test_foreign_technique_result_is_404_and_untouched(owner, friend, trained, db_factory):
    put_plan(friend, make_plan())
    before = rows(db_factory, TechniqueResult)
    _, response = save(friend, analyzed(friend), result_id=trained["result_id"])
    assert response.status_code == 404
    assert friend.delete(f"/api/technique/results/{trained['result_id']}").status_code == 404
    assert rows(db_factory, TechniqueResult) == before
    assert [r["id"] for r in owner.get("/api/technique/results").json()] == [trained["result_id"]]

    mine, response = save(friend, analyzed(friend))
    assert response.status_code == 204
    assert [r["id"] for r in friend.get("/api/technique/results").json()] == [mine]
    assert friend.delete(f"/api/technique/results/{mine}").status_code == 204
    assert friend.delete(f"/api/technique/results/{mine}").status_code == 204  # powtórka z kolejki


def test_builder_names_and_activation_are_per_account(owner, friend, trained):
    plan = preview(owner).json()["plan"]
    mine = commit(owner, plan).json()
    before = plans(owner)
    theirs = commit(friend, plan).json()
    assert theirs["plan_name"] == mine["plan_name"]  # bez „(2)” z powodu planu innego konta
    assert plans(owner) == before
    assert [(p["id"], p["is_active"]) for p in plans(friend)] == [(theirs["plan_id"], True)]


def test_seed_plan_belongs_to_the_owner(owner, friend, db_factory, tmp_path):
    """Aktywny plan o tej samej nazwie na innym koncie nie blokuje planu właściciela."""
    put_plan(friend, make_plan())
    (tmp_path / "plan_amp_2027.json").write_text(json.dumps(make_plan()), encoding="utf-8")
    for expected in ("wgrany", "już jest w bazie"):
        with db_factory() as db:
            assert seed_plan(db, tmp_path, OWNER).startswith(expected)
            db.commit()
    assert [p["is_active"] for p in plans(owner)] == [True]
    assert [p["is_active"] for p in plans(friend)] == [True]


# ====================================================================== zdrowie i waga


def sample(user_id: int, kind="weight", day=28, value=80.0, **over) -> HealthSample:
    base = {
        "user_id": user_id,
        "type": kind,
        "starts_at": dt.datetime(2026, 10, day, 6, tzinfo=dt.UTC),
        "source": "Zegarek",
        "value": value,
        "unit": "kg" if kind == "weight" else None,
    }
    return HealthSample(**(base | over))


def add(db_factory, *models) -> None:
    with db_factory() as db:
        db.add_all(models)
        db.commit()


def test_same_health_samples_live_side_by_side(owner, friend, db_factory):
    night = dt.datetime(2026, 10, 27, 22, tzinfo=dt.UTC)
    for user_id, factor in ((OWNER, 1), (FRIEND, 2)):
        add(
            db_factory,
            sample(user_id, value=80.0 * factor),
            sample(user_id, "steps", value=4000 * factor),
            sample(
                user_id,
                "sleep",
                starts_at=night,
                ends_at=night + dt.timedelta(hours=4 * factor),
                label="asleep",
                value=None,
            ),
            sample(user_id, "heart_rate", value=50 * factor),
            sample(user_id, "spo2", value=99 - factor),
            sample(user_id, "active_energy", value=300 * factor),
        )
    for client, factor in ((owner, 1), (friend, 2)):
        summary = {s["type"]: s for s in client.get("/api/health/summary").json()}
        assert {k: s["count"] for k, s in summary.items()} == {
            "active_energy": 1,
            "heart_rate": 1,
            "sleep": 1,
            "spo2": 1,
            "steps": 1,
            "weight": 1,
        }
        assert summary["weight"]["last_value"] == 80.0 * factor
        steps = client.get("/api/health/steps", params={"today": TODAY}).json()
        assert steps["days"][-1]["steps"] == 4000 * factor
        recovery = client.get("/api/health/recovery", params={"today": TODAY}).json()
        assert recovery["nights"][-1]["sleep_min"] == 240 * factor
        vitals = client.get("/api/health/vitals", params={"today": TODAY}).json()["days"][-1]
        assert (vitals["heart_avg"], vitals["spo2_avg"], vitals["energy_kcal"]) == (
            50 * factor,
            99 - factor,
            300 * factor,
        )
        heart = client.get(f"/api/health/heart-rate/{TODAY}").json()
        assert [p["bpm"] for p in heart["points"]] == [50 * factor]
        weight = client.get("/api/weight", params={"today": TODAY}).json()
        assert [e["kg"] for e in weight["entries"]] == [80.0 * factor]


def test_server_token_goes_only_to_the_owner(owner, friend, db_factory):
    body = {"type": "steps", "starts": ["2026-10-28T06:00:00Z"], "values": [5000], "source": "iPh"}
    headers = {"Authorization": f"Bearer {INGEST_TOKEN}"}
    add(db_factory, sample(FRIEND, "steps", source="iPh", value=1))
    # Także z sesją drugiego konta: o koncie decyduje token, nie ciasteczko.
    for client, saved in ((friend, (1, 0)), (owner, (0, 0))):
        response = client.post("/api/health/ingest", json=body, headers=headers).json()
        assert (response["inserted"], response["updated"]) == saved
    assert {r["user_id"]: r["value"] for r in rows(db_factory, HealthSample)} == {
        OWNER: 5000,
        FRIEND: 1,
    }
    assert friend.get("/api/health/summary").json()[0]["last_value"] == 1


def test_ingest_before_first_login_creates_the_owner(client, db_factory):
    body = {"type": "steps", "starts": ["2026-10-28T06:00:00Z"], "values": [5000]}
    headers = {"Authorization": f"Bearer {INGEST_TOKEN}"}
    assert client.post("/api/health/ingest", json=body, headers=headers).status_code == 200
    assert [r["user_id"] for r in rows(db_factory, HealthSample)] == [OWNER]


def test_body_weight_is_per_account(owner, friend, db_factory):
    for client, kg in ((owner, 78.4), (friend, 95.0)):
        assert client.put(f"/api/weight/{TODAY}", json={"kg": kg}).status_code == 204
    for client, kg in ((owner, 78.4), (friend, 95.0)):
        found = client.get("/api/weight", params={"today": TODAY}).json()
        assert [e["kg"] for e in found["entries"]] == [kg] and found["trend_kg"] == kg
    assert friend.delete(f"/api/weight/{TODAY}").status_code == 204
    assert friend.delete(f"/api/weight/{TODAY}").status_code == 204
    assert friend.get("/api/weight", params={"today": TODAY}).json()["entries"] == []
    assert [(r["user_id"], r["kg"]) for r in rows(db_factory, BodyWeight)] == [(OWNER, 78.4)]


def test_meet_week_and_checks_are_per_account(owner, friend, trained, db_factory):
    put_plan(friend, make_plan())
    day = "2026-11-28"
    check = f"/api/meet-week/checks/{day}/fluids"
    for client, fluids, percent in ((owner, "płyny właściciela", 1.0), (friend, "moje", 2.0)):
        body = {"threshold_percent": percent, "days": [{"days_before": 1, "fluids": fluids}]}
        assert client.put("/api/meet-week", json=body).status_code == 204
        assert client.put(check, json={"done": True}).status_code == 204
    assert len(rows(db_factory, MeetWeek)) == len(rows(db_factory, MeetWeekCheck)) == 2
    assert friend.put(check, json={"done": False}).status_code == 204

    for client, fluids, percent, done in (
        (owner, "płyny właściciela", 1.0, True),
        (friend, "moje", 2.0, False),
    ):
        week = client.get("/api/meet-week").json()
        assert week["threshold_percent"] == percent
        assert [(i["text"], i["done"]) for d in week["days"] for i in d["items"]] == [
            (fluids, done)
        ]
        goal = client.get(f"/api/diary/fluid-goal/{day}").json()
        assert goal["goal_ml"] is None and fluids in goal["note"]  # szablon swojego konta


def test_caffeine_doses_are_per_account(owner, friend, db_factory):
    dose_id = uuid.uuid4()
    path = f"/api/diary/caffeine/{dose_id}"
    body = {"date": TODAY, "taken_at": f"{TODAY}T17:30:00+01:00", "mg": 200, "name": "Tabletka"}
    assert owner.put(path, json=body).status_code == 200
    before = rows(db_factory, CaffeineDose)

    assert friend.put(path, json={**body, "mg": 100, "name": "podmiana"}).status_code == 404
    assert friend.delete(path).status_code == 404
    assert rows(db_factory, CaffeineDose) == before
    assert friend.get(f"/api/diary/{TODAY}").json()["caffeine"]["total_mg"] == 0

    mine = f"/api/diary/caffeine/{uuid.uuid4()}"
    assert friend.put(mine, json={**body, "mg": 100}).status_code == 200
    assert owner.get(f"/api/diary/{TODAY}").json()["caffeine"]["total_mg"] == 200
    assert friend.get(f"/api/diary/{TODAY}").json()["caffeine"]["total_mg"] == 100
    assert friend.delete(mine).status_code == 204
    assert friend.delete(mine).status_code == 204  # powtórka z kolejki offline
    assert rows(db_factory, CaffeineDose) == before


def test_profile_and_fluid_goal_use_own_measurements(
    owner, friend, trained, db_factory, monkeypatch
):
    """Ten sam profil na obu kontach, ale waga, kroki i treningi tylko swoje."""
    monkeypatch.setattr("app.api.profile._today", lambda settings: dt.date(2026, 10, 28))
    profile = {
        "sex": "male", "birth_date": "1998-05-10", "height_cm": 180, "weight_kg": 70,
        "lifestyle": "sitting", "steps_per_day": 3000, "strength_sessions_week": 4,
        "strength_minutes": 75, "goal": "lose", "pace_kg_week": 0.5,
    }  # fmt: skip
    for client in (owner, friend):
        assert client.put("/api/profile", json=profile).status_code == 200
    add(db_factory, *(sample(OWNER, day=d, value=100.0) for d in (25, 26, 27, 28)))
    add(db_factory, *(sample(OWNER, "steps", day=d, value=9000) for d in range(10, 28)))

    measured = owner.get("/api/profile").json()["measured"]
    assert (measured["weight_kg"], measured["steps_per_day"]) == (100.0, 9000)
    measured = friend.get("/api/profile").json()["measured"]
    assert (measured["weight_kg"], measured["steps_per_day"]) == (None, None)
    assert measured["weight_days"] == 0
    assert friend.put("/api/profile", json=profile).json()["measured"]["weight_kg"] is None

    # 26.10 to dzień sesji t01-D1 właściciela, z zapisaną w niej masą ciała.
    assert owner.get("/api/diary/fluid-goal/2026-10-28").json()["body_kg"] == 100.0
    goal = friend.get("/api/diary/fluid-goal/2026-10-28").json()
    assert goal["body_kg"] == 70 and goal["training_ml"] == 0


# ====================================================================== Coach i AI

WEEK = "/api/coach/week/2026-10-28"


def test_coach_settings_and_notes_are_per_account(owner, friend, label_ai, db_factory):
    for client in (owner, friend):
        log_food(client, dt.date(2026, 10, 28))
    assert owner.put("/api/coach/settings", json={"share_health": True}).status_code == 204
    assert friend.get("/api/coach/settings").json() == {"share_health": False}
    assert friend.put("/api/coach/settings", json={"share_health": False}).status_code == 204
    assert owner.get("/api/coach/settings").json() == {"share_health": True}
    assert len(rows(db_factory, CoachSettings)) == 2

    label_ai.outcomes = [{**GOOD, "headline": "Dla właściciela."}]
    assert owner.post(WEEK).status_code == 200
    assert friend.get(WEEK).json()["note"] is None  # ten sam dzień i zakres
    label_ai.outcomes = [{**GOOD, "headline": "Dla kolegi."}]
    assert friend.post(WEEK).json()["note"]["headline"] == "Dla kolegi."
    assert owner.get(WEEK).json()["note"]["headline"] == "Dla właściciela."

    runs = {r["id"]: r["user_id"] for r in rows(db_factory, AiRun)}
    notes = rows(db_factory, CoachNote)
    assert {(n["user_id"], runs[n["ai_run_id"]]) for n in notes} == {
        (OWNER, OWNER),
        (FRIEND, FRIEND),
    }


def test_coach_facts_read_only_own_training_weight_and_health(
    owner, friend, trained, db_factory, label_ai
):
    add(db_factory, *(sample(OWNER, day=d, value=100.0) for d in range(8, 29)))
    add(db_factory, *(sample(OWNER, "steps", day=d, value=9000) for d in range(1, 28)))
    dose = {"date": TODAY, "taken_at": f"{TODAY}T17:30:00+01:00", "mg": 390}
    owner.put(f"/api/diary/caffeine/{uuid.uuid4()}", json=dose)
    owner.put("/api/coach/settings", json={"share_health": True})
    areas = {f["area"] for f in owner.get(WEEK).json()["facts"]}
    assert {"training", "weight", "health"} <= areas
    assert [f for f in friend.get(WEEK).json()["facts"] if f["area"] != "diet"] == []
    # Bez własnych danych nie ma czego wysłać: model nie dostaje faktów właściciela.
    assert friend.post(WEEK).status_code == 422
    assert label_ai.calls == []


@pytest.fixture
def usda(owner):
    generic_search.clear_cache()
    owner.app.dependency_overrides[get_fdc_client] = GenericFdc
    yield
    generic_search.clear_cache()


def ai_requests(client, food_id: int) -> dict:
    """Każdy endpoint, który woła model: zadanie w `ai_run` -> żądanie."""
    plan = preview(client).json()["plan"]
    review = {"plan": plan, "goal": "hypertrophy", "experience": "intermediate"}
    return {
        "label_to_food": lambda: client.post("/api/foods/label", **IMAGE),
        "meal_photo": lambda: client.post("/api/ai/meal/photo", **IMAGE),
        "text_to_items": lambda: client.post("/api/ai/meal/text", json={"text": "zupa"}),
        "supplement_label": lambda: client.post("/api/ai/supplement/label", **IMAGE),
        "food_query": lambda: client.get("/api/foods/search/generic", params={"q": "papryka"}),
        "food_query ": lambda: client.get(f"/api/foods/{food_id}/fdc"),
        "food_query  ": lambda: client.post(f"/api/diary/week/{TODAY}/autofill"),
        "plan_build": lambda: client.post("/api/training/builder/ai/preview", json=ANSWERS),
        "plan_review": lambda: client.post("/api/training/builder/manual/review", json=review),
        "week_review": lambda: client.post(WEEK),
        "day_summary": lambda: client.post(WEEK.replace("week", "day")),
    }


def test_every_ai_call_is_logged_on_the_calling_account(
    owner, friend, usda, label_ai, db_factory, settings
):
    with db_factory() as db:  # plan z AI jest tylko w Pro
        db.get(AppUser, FRIEND).tier = "pro"
        db.commit()
    log_food(friend, dt.date(2026, 10, 28), name="Płatki")
    food_id = rows(db_factory, MealEntry)[0]["food_id"]
    for name, call in ai_requests(friend, food_id).items():
        seen = len(rows(db_factory, AiRun))
        label_ai.outcomes = [ProviderUnavailable("awaria")] * 4  # także nieudane próby
        call()
        label_ai.outcomes = []
        with db_factory() as db:
            new = db.scalars(select(AiRun).order_by(AiRun.id).offset(seen)).all()
        assert new, name
        assert {(r.task, r.user_id) for r in new} == {(name.strip(), FRIEND)}, name
    assert owned(db_factory, AiRun, OWNER) == []

    # Zadanie w tle po zapisie wpisu nie ma żądania: konto dostaje w parametrze.
    settings.micros_autofill = True
    seen = len(rows(db_factory, AiRun))
    label_ai.outcomes = [{"query_en": "Peppers"}]
    log_food(friend, dt.date(2026, 10, 28), name="Papryka")
    assert len(owned(db_factory, AiRun, FRIEND)) == seen + 1
    assert owned(db_factory, AiRun, OWNER) == []


def test_usage_counts_only_own_runs(owner, friend, usda, label_ai):
    label_ai.outcomes = [estimate(item("zupa", grams=300))] * 2
    for _ in range(2):
        assert owner.post("/api/ai/meal/text", json={"text": "zupa"}).status_code == 200
    assert friend.get("/api/ai/usage").json()["runs"] == 0
    assert friend.post("/api/foods/label", **IMAGE).status_code == 200
    assert [t["task"] for t in friend.get("/api/ai/usage").json()["by_task"]] == ["label_to_food"]
    assert [(t["task"], t["runs"]) for t in owner.get("/api/ai/usage").json()["by_task"]] == [
        ("text_to_items", 2)
    ]


def test_diary_entry_links_only_own_ai_run(owner, friend, label_ai, db_factory):
    label_ai.outcomes = [estimate(item("zupa", grams=300))]
    run_id = owner.post("/api/ai/meal/text", json={"text": "zupa"}).json()["ai_run_id"]
    for client, linked in ((friend, None), (owner, run_id)):
        entry_id = uuid.uuid4()
        body = {
            "date": TODAY,
            "meal_slot": "lunch",
            "amount": 100,
            "source": "text",
            "ai_run_id": run_id,
            "estimate": {"name": "zupa", "per_100": {"kcal": 50}},
        }
        assert client.put(f"/api/diary/entries/{entry_id}", json=body).status_code == 200
        with db_factory() as db:
            assert db.get(MealEntry, entry_id).ai_run_id == linked


# ====================================================================== całość


def test_client_cannot_choose_the_account(owner, friend, trained):
    """`user_id` w adresie, treści albo nagłówku nie ma żadnego znaczenia."""
    params = {"today": TODAY, "user_id": OWNER}
    assert friend.get("/api/training/season", params=params).json()["plan_name"] is None
    assert friend.get("/api/weight", params=params).json()["entries"] == []
    body = {"kg": 90, "user_id": OWNER}
    headers = {"X-User-Id": "1"}
    assert friend.put(f"/api/weight/{TODAY}", json=body, headers=headers).status_code == 204
    kinds = {e["source"] for e in owner.get("/api/weight", params=params).json()["entries"]}
    assert kinds == {"session"}  # tylko masa ciała z sesji właściciela


def test_user_id_never_comes_from_the_request(owner):
    """Żaden endpoint nie ma `user_id` w adresie, parametrach ani treści żądania."""
    schema = owner.app.openapi()
    assert len(schema["paths"]) > 60
    assert "user_id" not in json.dumps(schema)


def test_deleting_an_account_removes_only_its_data(owner, friend, trained, db_factory):
    """Klucze obce `ON DELETE CASCADE`: znikają dane konta #2, dane #1 zostają."""
    put_plan(friend, make_plan())
    assert entry(friend, kg=60, done=True) == 204
    friend.put(f"/api/weight/{TODAY}", json={"kg": 95})
    friend.put("/api/coach/settings", json={"share_health": True})
    add(db_factory, sample(FRIEND), sample(OWNER))
    kept = rows(db_factory, SetLog)
    with db_factory() as db:
        db.execute(text("DELETE FROM app_user WHERE id = 2"))
        db.commit()
        for model in (Plan, HealthSample, BodyWeight, CoachSettings):
            others = select(func.count()).select_from(model).where(model.user_id == FRIEND)
            assert db.scalar(others) == 0, model.__tablename__
    assert rows(db_factory, SetLog) == [r for r in kept if r["plan_id"] == trained["plan_id"]]
    assert len(rows(db_factory, HealthSample)) == 1
