"""Płyny w ciągu dnia (08.12.2026): napoje w posiłku „Napoje” i kafelek w Diecie."""

import uuid

import pytest

from app.core.diary import MEAL_SLOTS, day_totals
from app.core.fluids import DRINKS_SLOT, WATER_PER_100, fluids_ml, recent_drinks

DAY = "2026-12-07"
EAN = "5900000000015"  # produkt z conftest (97 kcal na 100 g)


# ---------- logika ----------


def test_fluids_count_only_drinks():
    entries = [
        {"meal_slot": "drinks", "amount": 250},
        {"meal_slot": "drinks", "amount": 500},
        {"meal_slot": "breakfast", "amount": 200},  # kawa przy śniadaniu: nie w kafelku
    ]
    assert fluids_ml(entries) == 750
    assert fluids_ml([]) == 0


def test_drinks_are_last_slot_and_count_to_day():
    assert MEAL_SLOTS[-1] == DRINKS_SLOT
    result = day_totals(
        [
            {"meal_slot": "drinks", "kcal": 225, "sugars_g": 55},
            {"meal_slot": "lunch", "kcal": 600, "sugars_g": 5},
        ]
    )
    assert result["totals"]["kcal"] == 825  # kalorie napoju liczą się do dnia
    assert list(result["by_slot"]) == ["lunch", "drinks"]


def test_water_has_values_not_missing_data():
    # Brak danych to NULL; woda naprawdę nie ma kalorii, więc zera są wartościami.
    assert all(value is not None for value in WATER_PER_100.values())
    assert WATER_PER_100["kcal"] == 0


def test_recent_drinks_water_first_then_newest_once():
    entries = [  # od najnowszego
        {"food_id": 5, "amount": 500},
        {"food_id": 1, "amount": 300},
        {"food_id": 5, "amount": 250},
        {"food_id": 6, "amount": 330},
        {"food_id": None, "amount": 200},  # szacunek bez produktu
        {"food_id": 1, "amount": 200},
    ]
    assert recent_drinks(entries, water_id=1) == [(1, 300), (5, 500), (6, 330)]
    assert recent_drinks([], water_id=1) == [(1, None)]
    assert recent_drinks(entries, water_id=1, limit=2) == [(1, 300), (5, 500)]


# ---------- API ----------


def _drink(client, food_id, amount, entry_id=None, slot="drinks"):
    entry_id = entry_id or str(uuid.uuid4())
    body = {"date": DAY, "meal_slot": slot, "food_id": food_id, "amount": amount}
    response = client.put(f"/api/diary/entries/{entry_id}", json={**body, "source": "manual"})
    assert response.status_code == 200, response.text
    return response.json()


def test_water_is_created_once_and_listed_first(logged_in):
    first = logged_in.get("/api/foods/drinks")
    assert first.status_code == 200
    drinks = first.json()
    assert [d["food"]["name"] for d in drinks] == ["Woda"]
    water = drinks[0]["food"]
    assert (water["unit"], water["per_100"]["kcal"], drinks[0]["last_amount"]) == ("ml", 0, None)
    again = logged_in.get("/api/foods/drinks").json()
    assert again[0]["food"]["id"] == water["id"]  # bez drugiej wody


def test_drinks_sum_to_fluids_and_calories(logged_in):
    water = logged_in.get("/api/foods/drinks").json()[0]["food"]
    other = logged_in.get(f"/api/foods/barcode/{EAN}").json()
    _drink(logged_in, water["id"], 250)
    _drink(logged_in, water["id"], 500)
    _drink(logged_in, other["id"], 200)
    _drink(logged_in, other["id"], 100, slot="lunch")  # w posiłku: kalorie tak, płyny nie

    day = logged_in.get(f"/api/diary/{DAY}").json()
    assert day["fluids_ml"] == 950
    assert day["by_slot"]["drinks"]["kcal"] == pytest.approx(194)
    assert day["totals"]["kcal"] == pytest.approx(291)
    assert [e["meal_slot"] for e in day["entries"]][-1] == "drinks"

    drinks = logged_in.get("/api/foods/drinks").json()
    assert [(d["food"]["name"], d["last_amount"]) for d in drinks] == [
        ("Woda", 500),
        (other["name"], 200),
    ]


def test_empty_day_has_no_fluids(logged_in):
    assert logged_in.get(f"/api/diary/{DAY}").json()["fluids_ml"] == 0
