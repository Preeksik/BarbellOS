"""Suplementy (30.11.2026): porcja z etykiety, składniki spoza słownika, jednorazowe, zdjęcie."""

import uuid

import pytest

from app.ai.provider import RateLimited
from app.core.supplements import (
    Extra,
    clean_unit,
    default_dose,
    extra_errors,
    label_items,
    match_nutrient,
    portion_errors,
    portion_ratio,
)
from app.db.models import Nutrient

DAY = "2026-11-30"
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 64

# Etykieta kolagenu ze zgłoszenia: skład na 20 g, branych 5 g.
COLLAGEN = {
    "name": "KFD Premium Collagen+",
    "serving_amount": 20,
    "taken_amount": 5,
    "amount_unit": "g",
    "micros": [
        {"nutrient_id": "vit_c", "amount": 1000, "unit": "mg"},
        {"nutrient_id": "calcium", "amount": 240, "unit": "mg"},
        {"nutrient_id": "vit_d", "amount": 50, "unit": "µg"},
    ],
    "extras": [
        {"name": "Hydrolizat kolagenu", "amount": 12440, "unit": "mg"},
        {"name": "MSM", "amount": 1500, "unit": "mg"},
        {"name": "Kwas hialuronowy", "amount": 30, "unit": "mg"},
    ],
}


@pytest.fixture
def app(logged_in, db_factory):
    with db_factory() as db:
        db.add(Nutrient(id="vit_d", name_pl="Witamina D", unit="µg", grp="vitamin", rda=5))
        db.commit()
    return logged_in


def put(client, supplement_id=None, **body):
    supplement_id = supplement_id or str(uuid.uuid4())
    return supplement_id, client.put(f"/api/supplements/{supplement_id}", json=body)


def day(client, date=DAY):
    return client.get(f"/api/supplements/day/{date}").json()


def week_micro(client, nutrient_id, end=DAY):
    week = client.get(f"/api/diary/week/{end}").json()
    return next(m for m in week["micros"] if m["nutrient_id"] == nutrient_id)


# ---------------------------------------------------------------- core


def test_portion_ratio_and_errors():
    assert portion_ratio(20, 5) == 0.25 and portion_ratio(None, None) == 1
    assert portion_errors(None, None, None) == [] and portion_errors(20, 5, "g") == []
    assert portion_errors(20, None, "g") and portion_errors(0, 5, "g")
    assert portion_errors(20, 5, "łyżka") and portion_errors(20, 20_000, "g")
    assert default_dose(2.5, "g") == "2,5 g" and default_dose(None, "g") is None


def test_extra_errors():
    assert extra_errors([Extra("Kolagen", 10, "g")]) == []
    assert extra_errors([Extra(" ", 10, "g")])
    assert extra_errors([Extra("Kolagen", 0, "g")])
    assert extra_errors([Extra("Kolagen", 10, "garść")])


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Witamina C / Vitamin C", "vit_c"),
        ("Wapń", "calcium"),
        ("Witamina D3 (cholekalcyferol)", "vit_d"),
        ("Magnez", "magnesium"),
        ("Cytrynian magnezu", None),  # masa związku, nie magnezu
        ("Hydrolizat kolagenu / Collagen hydrolyzate", None),
        ("Ekstrakt z żywicy kadzidłowca (Boswellia serrata)", None),
    ],
)
def test_match_nutrient(name, expected):
    assert match_nutrient(name) == expected


def test_label_items():
    items = label_items(
        [
            ("Witamina C / Vitamin C", 1, "g"),
            ("Witamina C", 80, "mg"),  # powtórka nie nadpisuje pierwszej
            ("Witamina D", 2000, "j.m."),
            ("Witamina A", 800, "IU"),  # tej jednostki nie przeliczamy
            ("Hydrolizat kolagenu / Collagen hydrolyzate", 12440, "mg"),
            ("Bez ilości", 0, "mg"),
            ("Dziwne", 5, "garści"),
        ]
    )
    assert [(i.nutrient_id, i.name, i.amount, i.unit) for i in items] == [
        ("vit_c", "Witamina C", 1000, "mg"),
        (None, "Witamina C", 80, "mg"),
        ("vit_d", "Witamina D", 2000, "IU"),
        (None, "Witamina A", 800, "IU"),
        (None, "Hydrolizat kolagenu", 12440, "mg"),
    ]
    assert clean_unit("mcg") == "µg" and clean_unit(" MG ") == "mg"


# ---------------------------------------------------------------- porcja i składniki


def test_collagen_from_the_label(app):
    supplement_id, response = put(app, **COLLAGEN)
    assert response.status_code == 204, response.text
    (item,) = day(app)["supplements"]
    assert item["dose"] == "5 g" and item["only_on"] is None
    amounts = {m["nutrient_id"]: (m["amount"], m["label_amount"]) for m in item["micros"]}
    assert amounts == {"vit_c": (250, 1000), "calcium": (60, 240), "vit_d": (12.5, 50)}
    assert [(e["name"], e["amount"], e["label_amount"]) for e in item["extras"]] == [
        ("Hydrolizat kolagenu", 3110, 12440),
        ("MSM", 375, 1500),
        ("Kwas hialuronowy", 7.5, 30),
    ]
    app.put(f"/api/supplements/day/{DAY}", json={"taken_ids": [supplement_id]})
    assert week_micro(app, "vit_c")["supplement_amount"] == pytest.approx(250 / 7)


def test_change_of_taken_amount_rescales_from_the_label(app):
    supplement_id, _ = put(app, **COLLAGEN)
    put(app, supplement_id, **{**COLLAGEN, "taken_amount": 10, "dose": "dwie miarki"})
    (item,) = day(app)["supplements"]
    assert item["dose"] == "dwie miarki"
    vit_c = next(m for m in item["micros"] if m["nutrient_id"] == "vit_c")
    assert (vit_c["amount"], vit_c["label_amount"]) == (500, 1000)


def test_only_extras_are_enough(app):
    _, response = put(
        app, name="Kolagen", dose="5 g", extras=[{"name": "Kolagen", "amount": 5, "unit": "g"}]
    )
    assert response.status_code == 204
    (item,) = day(app)["supplements"]
    assert item["extras"][0]["amount"] == 5 and item["micros"] == []


def test_dose_without_portion_works_as_before(app):
    _, response = put(
        app,
        name="Witamina D",
        dose="2000 IU",
        micros=[{"nutrient_id": "vit_d", "amount": 2000, "unit": "IU"}],
    )
    assert response.status_code == 204
    (item,) = day(app)["supplements"]
    assert item["micros"] == [{"nutrient_id": "vit_d", "amount": 50, "label_amount": 50}]


@pytest.mark.parametrize(
    "bad",
    [
        {"serving_amount": 20},
        {"serving_amount": 20, "taken_amount": 5, "amount_unit": "wiadro"},
        {"extras": [{"name": "Kolagen", "amount": -1, "unit": "mg"}]},
        {"extras": [{"name": "Kolagen", "amount": 1, "unit": "wiadro"}]},
    ],
)
def test_bad_input_changes_nothing(app, bad):
    _, response = put(app, name="Kolagen", **bad)
    assert response.status_code == 422
    assert day(app)["supplements"] == []


# ---------------------------------------------------------------- jednorazowe

ONCE = {
    "name": "Witamina C 1000",
    "dose": "1 g",
    "micros": [{"nutrient_id": "vit_c", "amount": 1000, "unit": "mg"}],
    "only_on": DAY,
}


def test_one_off_is_ticked_and_only_on_its_day(app):
    put(app, name="Kreatyna", dose="5 g")
    supplement_id, response = put(app, **ONCE)
    assert response.status_code == 204
    today = day(app)
    assert [s["name"] for s in today["supplements"]] == ["Kreatyna", "Witamina C 1000"]
    assert today["taken_ids"] == [supplement_id]
    assert week_micro(app, "vit_c")["supplement_amount"] == pytest.approx(1000 / 7)
    tomorrow = day(app, "2026-12-01")
    assert [s["name"] for s in tomorrow["supplements"]] == ["Kreatyna"]
    assert tomorrow["yesterday_ids"] == []  # „To co wczoraj" nie ciągnie jednorazowych
    assert [s["name"] for s in tomorrow["recent_once"]] == ["Witamina C 1000"]
    assert today["recent_once"] == []


def test_repeated_write_does_not_tick_again(app):
    supplement_id, _ = put(app, **ONCE)
    app.put(f"/api/supplements/day/{DAY}", json={"taken_ids": []})
    put(app, supplement_id, **ONCE)
    assert day(app)["taken_ids"] == []


def test_one_off_can_stay_for_good(app):
    supplement_id, _ = put(app, **ONCE)
    put(app, supplement_id, **{**ONCE, "only_on": None})
    tomorrow = day(app, "2026-12-01")
    assert [s["name"] for s in tomorrow["supplements"]] == ["Witamina C 1000"]
    assert tomorrow["recent_once"] == []
    # Zapis bez pola `only_on` (z kolejki sprzed tej wersji) niczego nie zmienia.
    put(app, supplement_id, name="Witamina C 1000")
    assert len(day(app, "2026-12-01")["supplements"]) == 1


def test_deleted_one_off_leaves_no_vitamins(app):
    supplement_id, _ = put(app, **ONCE)
    for _ in range(2):
        assert app.delete(f"/api/supplements/{supplement_id}").status_code == 204
    assert day(app)["supplements"] == []
    assert week_micro(app, "vit_c")["supplement_amount"] == 0
    assert day(app, "2026-12-01")["recent_once"] == []


def test_recent_one_offs_are_unique_and_limited(app):
    for n in range(8):
        put(app, **{**ONCE, "name": f"Suplement {n % 7}", "only_on": f"2026-11-{10 + n}"})
    names = [s["name"] for s in day(app)["recent_once"]]
    assert names == ["Suplement 0", "Suplement 6", "Suplement 5", "Suplement 4", "Suplement 3"]


def test_ticking_keeps_history_of_removed_supplements(app):
    """Błąd do 30.11.2026: odhaczenie czegokolwiek kasowało odhaczenia usuniętych z listy."""
    old, _ = put(app, **{**ONCE, "only_on": None})
    other, _ = put(app, name="Kreatyna")
    app.put(f"/api/supplements/day/{DAY}", json={"taken_ids": [old]})
    app.delete(f"/api/supplements/{old}")
    app.put(f"/api/supplements/day/{DAY}", json={"taken_ids": [other]})
    assert week_micro(app, "vit_c")["supplement_amount"] == pytest.approx(1000 / 7)
    app.post(f"/api/supplements/day/{DAY}/as-yesterday")
    assert week_micro(app, "vit_c")["supplement_amount"] == pytest.approx(1000 / 7)


# ---------------------------------------------------------------- zdjęcie etykiety


def photo(client):
    return client.post(
        "/api/ai/supplement/label", content=JPEG, headers={"Content-Type": "image/jpeg"}
    )


def test_label_photo_fills_a_draft(app, label_ai):
    label_ai.outcomes = [
        {
            "name": "Premium Collagen+",
            "serving_amount": 20,
            "serving_unit": "g",
            "items": [
                {"name": "Hydrolizat kolagenu", "amount": 12440, "unit": "mg"},
                {"name": "Witamina C", "amount": 1000, "unit": "mg"},
            ],
        }
    ]
    body = photo(app).json()
    assert (body["serving_amount"], body["amount_unit"]) == (20, "g")
    assert [(i["nutrient_id"], i["amount"]) for i in body["items"]] == [
        (None, 12440),
        ("vit_c", 1000),
    ]
    assert day(app)["supplements"] == []  # szkic niczego nie zapisuje
    usage = app.get("/api/ai/usage").json()
    assert [t["task"] for t in usage["by_task"]] == ["supplement_label"]


def test_label_photo_without_table_or_serving(app, label_ai):
    empty = {"name": None, "serving_amount": None, "serving_unit": None, "items": []}
    label_ai.outcomes = [
        empty,
        {**empty, "serving_amount": 20, "items": [{"name": "Magnez", "amount": 100, "unit": "mg"}]},
    ]
    assert photo(app).status_code == 422
    body = photo(app).json()
    assert body["serving_amount"] is None and body["amount_unit"] is None
    not_image = app.post("/api/ai/supplement/label", content=b"tekst" * 20)
    assert not_image.status_code == 415


def test_label_failure_speaks_about_the_label(app, label_ai):
    label_ai.outcomes = [RateLimited(), RateLimited()]
    response = photo(app)
    assert response.status_code == 429 and "skład ręcznie" in response.json()["detail"]
