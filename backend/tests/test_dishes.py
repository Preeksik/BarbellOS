"""Dania (30.11.2026): kilka wpisów jako jedna pozycja, zapis dania i ulubione posiłki."""

import uuid

import pytest

DISH = str(uuid.uuid4())


def put(client, entry_id=None, **body):
    payload = {
        "date": "2026-11-30",
        "meal_slot": "lunch",
        "amount": 100,
        "source": "text",
        **body,
    }
    return client.put(f"/api/diary/entries/{entry_id or uuid.uuid4()}", json=payload)


def estimate(name, kcal):
    per_100 = {"kcal": kcal, "protein_g": 10, "fat_g": 2, "carbs_g": 20}
    return {"name": name, "per_100": per_100, "micros_per_100": {"calcium": 50}}


def add(client, name, kcal, **body):
    response = put(client, estimate=estimate(name, kcal), **body)
    assert response.status_code == 200, response.text
    return response.json()


def day(client, date="2026-11-30"):
    return client.get(f"/api/diary/{date}").json()


@pytest.fixture
def dish(logged_in):
    """Danie z dwóch składników i osobny produkt."""
    items = [
        add(logged_in, "Ryż", 130, dish_id=DISH, dish_name=" Ryż z kurczakiem "),
        add(logged_in, "Kurczak", 165, dish_id=DISH, dish_name="Ryż z kurczakiem"),
        add(logged_in, "Banan", 89),
    ]
    return logged_in, items


def test_dish_entries_keep_their_values(dish):
    client, _ = dish
    body = day(client)
    assert [(e["dish_id"], e["dish_name"]) for e in body["entries"]] == [
        (DISH, "Ryż z kurczakiem"),
        (DISH, "Ryż z kurczakiem"),
        (None, None),
    ]
    assert body["totals"]["kcal"] == pytest.approx(130 + 165 + 89)
    # Witaminy liczą się z każdego składnika osobno.
    week = client.get("/api/diary/week/2026-11-30").json()
    calcium = next(m for m in week["micros"] if m["nutrient_id"] == "calcium")
    assert calcium["avg_amount"] == pytest.approx(150)


def test_change_of_amount_keeps_the_dish(dish):
    client, (rice, *_) = dish
    # Zapis bez pól dania (np. z kolejki sprzed tej wersji) nie rozbija dania.
    changed = put(client, rice["id"], food_id=rice["food_id"], amount=200).json()
    assert changed["dish_id"] == DISH and changed["values"]["kcal"] == pytest.approx(260)
    renamed = put(
        client, rice["id"], food_id=rice["food_id"], amount=200, dish_id=DISH, dish_name="Nowa"
    ).json()
    assert renamed["dish_name"] == "Nowa"


def test_split_back_into_products(dish):
    client, (rice, *_) = dish
    single = put(client, rice["id"], food_id=rice["food_id"], dish_id=None, dish_name=None).json()
    assert single["dish_id"] is None and single["dish_name"] is None
    assert single["values"]["kcal"] == pytest.approx(130)  # wartości bez zmian


def test_existing_entries_can_be_joined(dish):
    client, (*_, banana) = dish
    joined = put(client, banana["id"], food_id=banana["food_id"], dish_id=DISH, dish_name="Razem")
    assert joined.json()["dish_id"] == DISH


@pytest.mark.parametrize(
    "bad",
    [
        {"dish_id": DISH, "dish_name": "  "},
        {"dish_id": DISH},
        {"dish_id": None, "dish_name": "Bez identyfikatora"},
        {"dish_id": DISH, "dish_name": "x" * 121},
    ],
)
def test_dish_needs_both_id_and_name(logged_in, bad):
    assert put(logged_in, estimate=estimate("Ryż", 130), **bad).status_code == 422
    assert day(logged_in)["entries"] == []


def test_copied_dish_is_a_new_dish(dish):
    client, (rice, *_) = dish
    other = str(uuid.uuid4())
    copy = put(
        client,
        date="2026-12-01",
        source="copy",
        copy_of=rice["id"],
        dish_id=other,
        dish_name="Ryż z kurczakiem",
    ).json()
    assert copy["dish_id"] == other and copy["values"]["kcal"] == pytest.approx(130)
    # Bez wskazania dania kopia jest osobnym wpisem.
    alone = put(client, date="2026-12-01", source="copy", copy_of=rice["id"]).json()
    assert alone["dish_id"] is None


def test_recent_meals_carry_the_dish(dish):
    client, _ = dish
    (meal,) = client.get("/api/diary/recent-meals/2026-12-01").json()
    assert [e["dish_name"] for e in meal["entries"]][:2] == ["Ryż z kurczakiem"] * 2


# ---------------------------------------------------------------- zapisane dania


def test_save_dish_and_favorite(dish):
    client, (rice, chicken, _) = dish
    meal_id = str(uuid.uuid4())
    url = f"/api/meals/{meal_id}"
    body = {"name": "Ryż z kurczakiem", "entry_ids": [rice["id"], chicken["id"]], "as_dish": True}
    assert client.put(url, json=body).status_code == 204
    (meal,) = client.get("/api/meals").json()
    assert meal["as_dish"] is True and meal["favorite"] is False
    assert meal["totals"]["kcal"] == pytest.approx(295)
    for _ in range(2):
        assert client.put(f"{url}/favorite", json={"favorite": True}).status_code == 204
    assert client.get("/api/meals").json()[0]["favorite"] is True
    # Zmiana składu bez pola `as_dish` zostawia danie i gwiazdkę.
    assert client.put(url, json={"name": "Ryż", "entry_ids": [rice["id"]]}).status_code == 204
    (meal,) = client.get("/api/meals").json()
    assert (meal["name"], meal["as_dish"], meal["favorite"]) == ("Ryż", True, True)
    assert client.put(f"{url}/favorite", json={"favorite": False}).status_code == 204
    assert client.get("/api/meals").json()[0]["favorite"] is False


def test_plain_set_stays_a_set(dish):
    client, (rice, *_) = dish
    client.put(f"/api/meals/{uuid.uuid4()}", json={"name": "Zestaw", "entry_ids": [rice["id"]]})
    assert client.get("/api/meals").json()[0]["as_dish"] is False


def test_favorite_of_missing_meal(logged_in, client):
    url = f"/api/meals/{uuid.uuid4()}/favorite"
    assert logged_in.put(url, json={"favorite": True}).status_code == 404
