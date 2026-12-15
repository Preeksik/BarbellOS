"""Kreator planu (etap 7, krok 2): podgląd gotowego planu i zapis jako nowy plan."""

from app.db.models import Plan
from tests.training_plan import make_plan

ANSWERS = {
    "goal": "hypertrophy",
    "experience": "intermediate",
    "days_per_week": 3,
    "session_minutes": 60,
    "equipment": "full_gym",
    "injuries": ["low_back"],
    "weeks": 8,
    "start_date": "2026-12-21",
}


def preview(client, **over):
    return client.post("/api/training/builder/preset/preview", json={**ANSWERS, **over})


def commit(client, plan: dict, **extra):
    return client.post(
        "/api/training/builder/commit", json={"plan": plan, "source": "preset", **extra}
    )


def test_preview_returns_plan_summary_and_warnings(logged_in):
    response = preview(logged_in, notes="Bez wykroków")
    assert response.status_code == 200
    body = response.json()
    assert body["plan"]["meta"]["mode"] == "general"
    assert body["plan"]["meta"]["source"] == "preset"
    summary = body["summary"]
    assert (summary["split_label"], summary["weeks"], summary["sessions_per_week"]) == (
        "FBW 3×",
        8,
        3,
    )
    assert summary["est_minutes"] <= 60
    assert summary["weekly_sets"][0] == {"group": "chest", "label": "Klatka", "sets": 9}
    assert any("dolny odcinek pleców" in a for a in summary["adaptations"])
    assert any("Ułóż z AI" in w for w in body["warnings"])
    # Podgląd niczego nie zapisuje.
    assert logged_in.get("/api/training/plans").json()["plans"] == []


def test_preview_rejects_bad_answers(logged_in):
    assert preview(logged_in, days_per_week=7).status_code == 422
    assert preview(logged_in, session_minutes=50).status_code == 422
    assert preview(logged_in, injuries=["neck"]).status_code == 422
    assert preview(logged_in, preferred_weekdays=[0, 9, 3]).status_code == 422
    assert preview(logged_in, goal="bulk").status_code == 422


def test_preview_requires_login(client):
    assert client.post("/api/training/builder/preset/preview", json=ANSWERS).status_code == 401


def test_commit_creates_active_preset_next_to_existing_plans(logged_in, db_factory):
    amp = logged_in.put("/api/training/plan", json={"plan": make_plan()}).json()["plan_id"]
    logged_in.put("/api/training/sessions/t01-D1/entries/0", json={"kg": 150, "done": True})
    plan = preview(logged_in).json()["plan"]

    response = commit(logged_in, plan)
    assert response.status_code == 200
    body = response.json()
    assert (body["plan_name"], body["weeks"], body["sessions"]) == ("FBW 3× · Budowa mięśni", 8, 24)

    listed = logged_in.get("/api/training/plans").json()["plans"]
    assert [(p["id"], p["is_active"], p["source"]) for p in listed] == [
        (body["plan_id"], True, "preset"),
        (amp, False, "import"),
    ]
    season = logged_in.get("/api/training/season", params={"today": "2026-12-21"}).json()
    assert (season["mode"], season["plan_id"]) == ("general", body["plan_id"])
    week = logged_in.get("/api/training/week/0").json()
    assert week["sessions"][0]["exercises"][0]["muscle_label"]

    # Plan AMP i jego dziennik nietknięte.
    logged_in.put(f"/api/training/plans/{amp}/activate")
    entry = logged_in.get("/api/training/week/0").json()["sessions"][0]["exercises"][0]["entry"]
    assert entry["kg"] == 150
    with db_factory() as db:
        row = db.get(Plan, body["plan_id"])
        assert (row.mode, row.source, row.data["meta"]["name"]) == (
            "general",
            "preset",
            "FBW 3× · Budowa mięśni",
        )


def test_commit_twice_gets_unique_name(logged_in):
    plan = preview(logged_in).json()["plan"]
    first = commit(logged_in, plan).json()
    second = commit(logged_in, plan).json()
    third = commit(logged_in, plan, custom_name="  Mój plan  ").json()
    fourth = commit(logged_in, plan, custom_name="Mój plan").json()
    blank = commit(logged_in, plan, custom_name="   ").json()
    assert blank["plan_name"] == "FBW 3× · Budowa mięśni (3)"  # pusta nazwa = nazwa z planu
    assert first["plan_name"] == "FBW 3× · Budowa mięśni"
    assert second["plan_name"] == "FBW 3× · Budowa mięśni (2)"
    assert (third["plan_name"], fourth["plan_name"]) == ("Mój plan", "Mój plan (2)")
    assert len({first["plan_id"], second["plan_id"], third["plan_id"], fourth["plan_id"]}) == 4


def test_commit_name_never_matches_existing_import(logged_in):
    """Nazwa jak plan z importu nie aktualizuje go: kreator zawsze tworzy nowy plan."""
    amp = make_plan()
    amp_id = logged_in.put("/api/training/plan", json={"plan": amp}).json()["plan_id"]
    plan = preview(logged_in).json()["plan"]
    body = commit(logged_in, plan, custom_name="Plan testowy").json()
    assert body["plan_name"] == "Plan testowy (2)" and body["plan_id"] != amp_id


def test_commit_without_activation_keeps_active_plan(logged_in):
    amp = logged_in.put("/api/training/plan", json={"plan": make_plan()}).json()["plan_id"]
    plan = preview(logged_in).json()["plan"]
    commit(logged_in, plan, activate=False)
    active = [
        p["id"] for p in logged_in.get("/api/training/plans").json()["plans"] if p["is_active"]
    ]
    assert active == [amp]


def test_commit_rejects_broken_or_powerlifting_plan(logged_in):
    plan = preview(logged_in).json()["plan"]
    broken = {**plan, "weeks": []}
    assert commit(logged_in, broken).status_code == 422
    assert commit(logged_in, make_plan()).status_code == 422  # plan trójbojowy
    bad_source = logged_in.post(
        "/api/training/builder/commit", json={"plan": plan, "source": "import"}
    )
    assert bad_source.status_code == 422
    assert logged_in.get("/api/training/plans").json()["plans"] == []
