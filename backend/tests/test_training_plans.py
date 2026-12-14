"""Wiele planów i tryb ogólny (etap 7, Krok 1B): import, przełączanie, archiwum, postęp."""

from app.db.models import Plan
from tests.training_plan import make_general_plan, make_plan

TODAY = "2026-12-03"


def put(client, plan: dict, **extra):
    return client.put("/api/training/plan", json={"plan": plan, **extra})


def entry(client, key: str, index: int, **body):
    response = client.put(f"/api/training/sessions/{key}/entries/{index}", json=body)
    assert response.status_code == 204


def plans(client) -> list[dict]:
    response = client.get("/api/training/plans")
    assert response.status_code == 200
    return response.json()["plans"]


def season(client) -> dict:
    return client.get("/api/training/season", params={"today": TODAY}).json()


def test_import_new_name_keeps_other_plans_and_logs(logged_in):
    first = put(logged_in, make_plan()).json()
    assert first["created"] is True
    entry(logged_in, "t01-D1", 0, kg=150, rpe=8, done=True)

    second = put(logged_in, make_general_plan()).json()
    assert second["created"] is True and second["plan_id"] != first["plan_id"]
    assert (second["plan_name"], second["weeks"], second["sessions"]) == ("Góra / dół", 3, 6)

    listed = plans(logged_in)
    assert [p["name"] for p in listed] == ["Góra / dół", "Plan testowy"]  # aktywny pierwszy
    assert [p["is_active"] for p in listed] == [True, False]
    assert [p["mode"] for p in listed] == ["general", "powerlifting"]
    assert listed[0]["source"] == "import" and listed[0]["created_at"]
    assert listed[1]["done"] == 0 and listed[1]["sessions"] == 6
    assert (listed[0]["start"], listed[0]["end"]) == ("2026-11-30", "2026-12-20")

    # Przełączenie wraca do dziennika poprzedniego planu, nietkniętego importem.
    assert logged_in.put(f"/api/training/plans/{first['plan_id']}/activate").status_code == 204
    week = logged_in.get("/api/training/week/0").json()
    assert week["sessions"][0]["exercises"][0]["entry"]["kg"] == 150
    assert season(logged_in)["mode"] == "powerlifting"


def test_import_same_name_updates_in_place(logged_in):
    """AMP 2027: ponowny import tego samego pliku aktualizuje plan, dziennik zostaje."""
    first = put(logged_in, make_plan()).json()
    entry(logged_in, "t01-D1", 0, kg=150, rpe=8, done=True)
    plan = make_plan()
    plan["weeks"][0]["days"][0]["title"] = "Przysiad po zmianie"
    again = put(logged_in, plan).json()
    assert (again["created"], again["plan_id"]) == (False, first["plan_id"])
    assert len(plans(logged_in)) == 1
    session = logged_in.get("/api/training/week/0").json()["sessions"][0]
    assert session["title"] == "Przysiad po zmianie"
    assert session["exercises"][0]["entry"]["kg"] == 150


def test_import_activates_existing_plan_of_same_name(logged_in):
    pl = put(logged_in, make_plan()).json()["plan_id"]
    put(logged_in, make_general_plan())
    assert put(logged_in, make_plan()).json()["plan_id"] == pl
    assert [p["id"] for p in plans(logged_in) if p["is_active"]] == [pl]


def test_activate_is_idempotent_and_unknown_is_404(logged_in):
    pl = put(logged_in, make_plan()).json()["plan_id"]
    gen = put(logged_in, make_general_plan()).json()["plan_id"]
    for _ in range(2):
        assert logged_in.put(f"/api/training/plans/{pl}/activate").status_code == 204
    assert [p["id"] for p in plans(logged_in) if p["is_active"]] == [pl]
    assert logged_in.put("/api/training/plans/999/activate").status_code == 404
    assert season(logged_in)["plan_id"] == pl
    assert gen != pl


def test_archive_active_plan_hands_over_and_keeps_logs(logged_in, db_factory):
    pl = put(logged_in, make_plan()).json()["plan_id"]
    entry(logged_in, "t01-D1", 0, kg=150, rpe=8, done=True)
    gen = put(logged_in, make_general_plan()).json()["plan_id"]
    logged_in.put(f"/api/training/plans/{pl}/activate")

    assert logged_in.delete(f"/api/training/plans/{pl}").status_code == 204
    assert logged_in.delete(f"/api/training/plans/{pl}").status_code == 204  # powtórka
    assert [(p["id"], p["is_active"]) for p in plans(logged_in)] == [(gen, True)]
    assert season(logged_in)["plan_id"] == gen
    assert logged_in.put(f"/api/training/plans/{pl}/activate").status_code == 404
    assert logged_in.delete("/api/training/plans/999").status_code == 404

    # Archiwum nie kasuje danych: wiersz planu zostaje z datą archiwizacji.
    with db_factory() as db:
        row = db.get(Plan, pl)
        assert row.archived_at is not None and row.archived_at.tzinfo is not None
        assert row.is_active is False

    # Ten sam plik po archiwizacji to nowy plan, archiwum zostaje bez zmian.
    again = put(logged_in, make_plan()).json()
    assert again["created"] is True and again["plan_id"] not in (pl, gen)


def test_archive_last_plan_leaves_empty_season(logged_in):
    pl = put(logged_in, make_plan()).json()["plan_id"]
    logged_in.delete(f"/api/training/plans/{pl}")
    assert plans(logged_in) == []
    assert season(logged_in)["plan_name"] is None


def test_general_season_has_no_meet(logged_in):
    put(logged_in, make_general_plan())
    body = season(logged_in)
    assert body["mode"] == "general"
    assert body["countdowns"] == []
    assert body["headline"] == "Tydzień 1 z 3 · Baza"
    assert body["position"] == {"week": 0, "day": 1, "rest": False}
    assert [w["plate"] for w in body["weeks"]] == [None, None, None]

    week = logged_in.get("/api/training/week/0").json()
    assert (week["tm"], week["banner"], week["phase"]) == ({}, None, 1)
    ex = week["sessions"][0]["exercises"]
    assert (ex[0]["muscle_group"], ex[0]["muscle_label"]) == ("chest", "Klatka")
    assert ex[2]["muscle_label"] == "Biceps"
    assert ex[0]["load"] is None and ex[0]["plates"] is None and ex[0]["warmup"] is None
    assert ex[0]["cue"] == "Łopatki ściągnięte."
    assert ex[0]["progression"] is None  # brak wyniku: brak podpowiedzi


def test_general_progression_hint_from_last_result(logged_in):
    put(logged_in, make_general_plan())
    entry(logged_in, "g01-A", 0, kg=30, reps=10, rpe=8, done=True)
    entry(logged_in, "g01-A", 1, kg=50, reps=10, rpe=8, done=True)
    ex = logged_in.get("/api/training/week/1").json()["sessions"][0]["exercises"]
    assert ex[0]["progression"] == {
        "kind": "add",
        "kg": 32.5,
        "reps": 8,
        "text": "Zakres zrobiony: dołóż 2,5 kg → 32,5 × 8",
    }
    assert ex[0]["last"]["kg"] == 30
    assert ex[1]["progression"]["kind"] == "reps"  # 10 z 10-12
    assert ex[1]["progression"]["reps"] == 11


def test_powerlifting_has_no_progression_hint(logged_in):
    put(logged_in, make_plan())
    entry(logged_in, "t01-D1", 2, kg=20, reps=15, done=True)
    ex = logged_in.get("/api/training/week/1").json()["sessions"][0]["exercises"]
    assert all(e["progression"] is None for e in ex)
    assert ex[1]["last"]["kg"] == 20  # „Ostatnio" akcesoriów bez zmian


def test_general_plan_blocks_powerlifting_endpoints(logged_in):
    put(logged_in, make_general_plan())
    for path in ("/api/training/maxes", "/api/training/start"):
        assert logged_in.get(path).status_code == 409
    assert logged_in.put("/api/training/tm/1", json={"S": 100}).status_code == 409
    response = logged_in.put("/api/training/meet", json={"date": "2027-01-10", "today": TODAY})
    assert response.status_code == 409
    rules = logged_in.get("/api/training/rules").json()["sections"]
    assert [r["title"] for r in rules] == ["Progresja"]


def test_general_plan_keeps_weight_and_coach_without_meet(logged_in):
    put(logged_in, make_general_plan())
    weight = logged_in.get("/api/weight", params={"today": TODAY})
    assert weight.status_code == 200 and weight.json()["start"] is None
    meet_week = logged_in.get("/api/meet-week")
    assert meet_week.status_code == 200
    assert meet_week.json()["meet_date"] is None and meet_week.json()["days"] == []


def test_progress_volume_and_records(logged_in):
    put(logged_in, make_general_plan())
    entry(logged_in, "g01-A", 0, kg=30, reps=10, done=True)
    entry(logged_in, "g01-B", 0, kg=40, reps=8, done=True)
    entry(logged_in, "g02-A", 0, kg=32.5, reps=8, done=True)
    body = logged_in.get("/api/training/progress", params={"today": TODAY}).json()
    assert body["current_week"] == 0
    assert [w["key"] for w in body["weeks"]] == ["g01", "g02", "g03"]
    first = {g["group"]: (g["done"], g["planned"]) for g in body["weeks"][0]["groups"]}
    assert first["chest"] == (3, 3) and first["quads"] == (4, 4) and first["back"] == (0, 3)
    assert body["weeks"][0]["groups"][0]["label"] == "Klatka"
    records = {r["name"]: r for r in body["records"]}
    assert records["Wyciskanie hantli"]["kg"] == 32.5
    assert records["Przysiad goblet"]["label"] == "Czworogłowe"


def test_equipment_follows_active_plan(logged_in):
    put(logged_in, make_plan(), settings={"collars": True})
    put(logged_in, make_general_plan())
    body = logged_in.get("/api/training/equipment").json()
    assert (body["plan_name"], body["collars"]) == ("Góra / dół", False)
    assert logged_in.put("/api/training/equipment", json={"collars": True}).status_code == 204
    plans_list = plans(logged_in)
    logged_in.put(f"/api/training/plans/{plans_list[1]['id']}/activate")
    assert logged_in.get("/api/training/equipment").json()["plan_name"] == "Plan testowy"
