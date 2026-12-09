"""Kofeina dnia i cel płynów (08.12.2026)."""

import datetime as dt
import uuid
from zoneinfo import ZoneInfo

import pytest

from app.core.caffeine import (
    DAILY_LIMIT_MG,
    caffeine_day,
    caffeine_sources,
    dose_errors,
    entry_caffeine,
)
from app.core.fluids import fluid_goal_ml, meet_week_days_before
from app.fdc.client import parse_food
from app.off.client import parse_product
from tests.training_plan import make_plan

DAY = "2026-11-20"
EAN = "5900000000015"  # produkt z conftest (97 kcal na 100 g, bez kofeiny)
UTC = dt.UTC


# ---------- logika ----------


def test_entry_caffeine_reads_frozen_micros():
    assert entry_caffeine({"caffeine": {"amount": 160.0, "source": "label"}}) == 160
    assert entry_caffeine({"magnesium": {"amount": 4.0, "source": "label"}}) is None
    assert entry_caffeine(None) is None


def test_caffeine_day_sums_entries_and_doses():
    at = lambda h, d=20: dt.datetime(2026, 11, d, h, tzinfo=UTC)  # noqa: E731
    day, zone = dt.date(2026, 11, 20), ZoneInfo("Europe/Warsaw")
    result = caffeine_day(
        [
            {"caffeine_mg": 95.0, "created_at": at(7)},
            {"caffeine_mg": None, "created_at": at(20)},  # brak danych: nie liczy się
            {"caffeine_mg": 0.0, "created_at": at(21)},  # bez kofeiny: nie jest „ostatnią”
        ],
        [{"mg": 200.0, "taken_at": at(16)}],
        day,
        zone,
    )
    assert (result.total_mg, result.last_at, result.over_single) == (295, at(16), False)
    assert caffeine_day([], [{"mg": 250.0, "taken_at": at(9)}], day, zone).over_single
    empty = caffeine_day([], [], day, zone)
    assert (empty.total_mg, empty.last_at) == (0, None)
    assert DAILY_LIMIT_MG == 400


def test_entry_logged_another_day_counts_but_has_no_time():
    # Kawa dopisana 21.11 do 20.11: wchodzi do sumy, ale jej godzina to godzina zapisu.
    late = dt.datetime(2026, 11, 21, 9, tzinfo=UTC)
    result = caffeine_day(
        [{"caffeine_mg": 80.0, "created_at": late}], [], dt.date(2026, 11, 20), UTC
    )
    assert (result.total_mg, result.last_at) == (80, None)
    # 23:30 w Warszawie 20.11 to w UTC już 22:30 tego samego dnia: liczy się czas lokalny.
    evening = dt.datetime(2026, 11, 20, 22, 30, tzinfo=UTC)
    result = caffeine_day(
        [{"caffeine_mg": 80.0, "created_at": evening}],
        [],
        dt.date(2026, 11, 20),
        ZoneInfo("Europe/Warsaw"),
    )
    assert result.last_at == evening


def test_dose_errors():
    aware = dt.datetime(2026, 11, 20, 17, tzinfo=UTC)
    assert dose_errors(200, aware) == []
    assert dose_errors(0, aware) and dose_errors(1500, aware)
    assert dose_errors(200, aware.replace(tzinfo=None))  # godzina bez strefy


def test_fluid_goal_from_body_mass():
    assert fluid_goal_ml(86.4) == 3000
    assert fluid_goal_ml(75) == 2600  # 2625 ml zaokrąglone do 100
    meet = dt.date(2026, 11, 29)
    assert meet_week_days_before(dt.date(2026, 11, 27), meet, 7) == 2
    assert meet_week_days_before(dt.date(2026, 11, 29), meet, 7) == 0
    assert meet_week_days_before(dt.date(2026, 11, 21), meet, 7) is None
    assert meet_week_days_before(dt.date(2026, 11, 30), meet, 7) is None
    assert meet_week_days_before(dt.date(2026, 11, 27), None, 7) is None


def test_sources_read_caffeine():
    off = {
        "code": "5900000000022",
        "product": {
            "product_name": "Energetyk",
            "nutriments": {"energy-kcal_100g": 47, "caffeine_100g": 0.032},
        },
    }
    assert parse_product(off).micros["caffeine"] == pytest.approx(32)
    fdc = parse_food(
        {
            "fdcId": 171890,
            "description": "Beverages, coffee, brewed",
            "foodNutrients": [
                {"nutrientNumber": "208", "unitName": "KCAL", "value": 1},
                {"nutrientNumber": "262", "unitName": "MG", "value": 40},
            ],
        }
    )
    assert fdc.micros == {"caffeine": 40}


# ---------- API: kofeina ----------


def _energy_drink(client, caffeine=32):
    body = {
        "name": "Napój energetyczny",
        "unit": "ml",
        "per_100": {"kcal": 47, "carbs_g": 11, "sugars_g": 11},
        "caffeine_mg": caffeine,
    }
    response = client.put(f"/api/foods/custom/{uuid.uuid4()}", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def _entry(client, food_id, amount, slot="drinks"):
    body = {"date": DAY, "meal_slot": slot, "food_id": food_id, "amount": amount}
    response = client.put(f"/api/diary/entries/{uuid.uuid4()}", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def _dose(client, mg=200, at="2026-11-20T17:30:00+01:00", dose_id=None):
    dose_id = dose_id or str(uuid.uuid4())
    body = {"date": DAY, "taken_at": at, "mg": mg}
    return dose_id, client.put(f"/api/diary/caffeine/{dose_id}", json=body)


def test_caffeine_from_drinks_and_tablets(logged_in):
    drink = _energy_drink(logged_in)
    assert {m["nutrient_id"]: m["amount_per_100g"] for m in drink["micros"]} == {"caffeine": 32}
    entry = _entry(logged_in, drink["id"], 500)
    assert entry["caffeine_mg"] == pytest.approx(160)

    dose_id, response = _dose(logged_in)
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Tabletka z kofeiną"
    _dose(logged_in, dose_id=dose_id)  # powtórka z kolejki: ta sama dawka

    caffeine = logged_in.get(f"/api/diary/{DAY}").json()["caffeine"]
    assert caffeine["total_mg"] == pytest.approx(360)
    assert (caffeine["limit_mg"], caffeine["single_mg"]) == (400, 200)
    # Napój dopisany dziś do 20.11 nie ma godziny wypicia: ostatnia jest tabletka (w UTC).
    assert caffeine["last_at"].startswith("2026-11-20T16:30")
    assert [d["mg"] for d in caffeine["doses"]] == [200]
    assert caffeine["over_single"] is False

    for _ in range(2):
        assert logged_in.delete(f"/api/diary/caffeine/{dose_id}").status_code == 204
    caffeine = logged_in.get(f"/api/diary/{DAY}").json()["caffeine"]
    assert (caffeine["total_mg"], caffeine["doses"]) == (pytest.approx(160), [])


@pytest.mark.parametrize(
    "changes", [{"mg": 0}, {"mg": 1500}, {"taken_at": "2026-11-20T17:30:00"}, {"mg": "dużo"}]
)
def test_invalid_doses_are_rejected(logged_in, changes):
    body = {"date": DAY, "taken_at": "2026-11-20T17:30:00+01:00", "mg": 200, **changes}
    assert logged_in.put(f"/api/diary/caffeine/{uuid.uuid4()}", json=body).status_code == 422


def test_product_caffeine_fills_earlier_entries_without_changing_values(logged_in):
    food = logged_in.get(f"/api/foods/barcode/{EAN}").json()
    entry = _entry(logged_in, food["id"], 200, slot="breakfast")
    assert entry["caffeine_mg"] is None  # brak danych, nie zero
    body = {"name": food["name"], "unit": "g", "per_100": food["per_100"]}

    updated = logged_in.put(f"/api/foods/{food['id']}", json={**body, "caffeine_mg": 10})
    assert updated.status_code == 200, updated.text
    day = logged_in.get(f"/api/diary/{DAY}").json()
    assert day["entries"][0]["caffeine_mg"] == pytest.approx(20)  # brak uzupełniony
    assert day["entries"][0]["values"] == entry["values"]  # zamrożone makro bez zmian

    kept = logged_in.put(f"/api/foods/{food['id']}", json=body).json()  # pole pominięte
    assert any(m["nutrient_id"] == "caffeine" for m in kept["micros"])
    cleared = logged_in.put(f"/api/foods/{food['id']}", json={**body, "caffeine_mg": None})
    assert not any(m["nutrient_id"] == "caffeine" for m in cleared.json()["micros"])


def test_caffeine_is_not_a_vitamin(logged_in):
    _entry(logged_in, _energy_drink(logged_in)["id"], 500)
    week = logged_in.get(f"/api/diary/week/{DAY}").json()
    assert "caffeine" not in {m["nutrient_id"] for m in week["micros"]}
    supplement = {
        "name": "Kofeina",
        "micros": [{"nutrient_id": "caffeine", "amount": 200, "unit": "mg"}],
    }
    response = logged_in.put(f"/api/supplements/{uuid.uuid4()}", json=supplement)
    assert response.status_code == 422


# ---------- API: cel płynów ----------


def test_fluid_goal_needs_body_mass(logged_in):
    goal = logged_in.get(f"/api/diary/fluid-goal/{DAY}").json()
    assert goal["goal_ml"] is None and "zważ się" in goal["note"]
    assert logged_in.put(f"/api/weight/{DAY}", json={"kg": 75}).status_code == 204
    goal = logged_in.get(f"/api/diary/fluid-goal/{DAY}").json()
    assert (goal["goal_ml"], goal["body_kg"]) == (2600, 75)
    assert "35 ml na kg" in goal["note"]


def test_no_fluid_goal_in_meet_week(logged_in):
    assert logged_in.put("/api/training/plan", json={"plan": make_plan()}).status_code == 200
    template = {"threshold_percent": 2.5, "days": [{"days_before": 2, "fluids": "4 l do 18:00"}]}
    assert logged_in.put("/api/meet-week", json=template).status_code == 204
    assert logged_in.put("/api/weight/2026-11-20", json={"kg": 80}).status_code == 204

    before = logged_in.get("/api/diary/fluid-goal/2026-11-20").json()
    assert before["goal_ml"] == 2800  # 7 dni przed startem 29.11 jeszcze nie
    meet = logged_in.get("/api/diary/fluid-goal/2026-11-27").json()
    assert meet["goal_ml"] is None
    assert "4 l do 18:00" in meet["note"]
    empty = logged_in.get("/api/diary/fluid-goal/2026-11-28").json()
    assert empty["goal_ml"] is None and "szablonie" in empty["note"]


# ---------- źródła kofeiny w kafelku (09.12.2026) ----------


def test_caffeine_sources_recent_first_then_builtins():
    recent = [
        {"food_id": 7, "amount": 500, "caffeine_mg": 160},  # energetyk, ostatnio
        {"food_id": 3, "amount": 300, "caffeine_mg": None},  # bez danych o kofeinie
        {"food_id": 8, "amount": 100, "caffeine_mg": 0},  # 0 mg: nie jest źródłem
        {"food_id": 7, "amount": 250, "caffeine_mg": 80},  # starszy wpis tego samego
        {"food_id": 1, "amount": 60, "caffeine_mg": 127},  # espresso (wbudowane), podwójne
        {"food_id": None, "amount": 200, "caffeine_mg": 50},  # AI bez produktu
    ]
    builtins = [(1, 30), (2, 250)]
    assert caffeine_sources(recent, builtins) == [(7, 500), (1, 60), (2, 250)]
    assert caffeine_sources(recent, builtins, limit=1) == [(7, 500), (1, 30), (2, 250)]
    assert caffeine_sources([], builtins) == [(1, 30), (2, 250)]


def test_caffeine_sources_api(logged_in):
    sources = logged_in.get("/api/foods/caffeine-sources").json()
    assert [(s["food"]["name"], s["amount"]) for s in sources] == [
        ("Kawa czarna", 250),
        ("Espresso", 30),
        ("Herbata czarna", 250),
        ("Napój energetyczny", 500),
    ]
    assert [round(s["caffeine_mg"]) for s in sources] == [100, 64, 50, 160]
    assert sources[3]["food"]["macro_source"] == "estimated"
    # Drugie wywołanie nie zakłada produktów jeszcze raz.
    again = logged_in.get("/api/foods/caffeine-sources").json()
    assert [s["food"]["id"] for s in again] == [s["food"]["id"] for s in sources]

    # Podwójne espresso z kafelka to zwykły wpis w Napojach: kofeina, płyny i kalorie dnia.
    espresso = sources[1]["food"]
    entry = _entry(logged_in, espresso["id"], 60)
    assert entry["caffeine_mg"] == pytest.approx(127.2)
    day = logged_in.get(f"/api/diary/{DAY}").json()
    assert day["fluids_ml"] == 60 and day["caffeine"]["total_mg"] == pytest.approx(127.2)
    first = logged_in.get("/api/foods/caffeine-sources").json()[0]
    assert (first["food"]["name"], first["amount"]) == ("Espresso", 60)
    # Produkt bez kofeiny (np. woda) nie jest źródłem.
    water = logged_in.get("/api/foods/drinks").json()[0]["food"]
    _entry(logged_in, water["id"], 500)
    names = [s["food"]["name"] for s in logged_in.get("/api/foods/caffeine-sources").json()]
    assert "Woda" not in names and len(names) == 4
