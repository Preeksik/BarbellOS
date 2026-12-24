"""Izolacja kont (etap 8, krok 3): dieta, produkty, posiłki, suplementy, cele i profil.

Dwa zalogowane konta na jednej bazie (`owner` i `friend` w `conftest.py`). `food` jest
hybrydowe: katalog wspólny (`owner_id` puste) i prywatne produkty kont. Trening, zdrowie
i Coach: `test_isolation_step2.py`. Migracja 0028 jest w `test_migrations.py`.
"""

import datetime as dt
import json
import re
import uuid

import pytest
from sqlalchemy import func, select, text

from app.ai.provider import ProviderUnavailable
from app.api.deps import get_fdc_client
from app.core.caffeine import BUILTIN_DRINKS
from app.core.fluids import WATER_CLIENT_ID
from app.db import repo
from app.db.models import (
    AiRun,
    AppUser,
    DailyTarget,
    Food,
    FoodNutrient,
    InviteCode,
    MealEntry,
    MealTemplate,
    MealTemplateItem,
    Supplement,
    SupplementIntake,
    SupplementNutrient,
    UserFoodFavorite,
    UserProfile,
)
from app.fdc.client import FdcFood
from app.services import micros_fill
from tests.test_ai_meals import estimate, item
from tests.test_isolation_step2 import FRIEND, OWNER, TODAY, add, owned, rows, sample

BARCODE = "5900000000015"  # jest w `fake_fetch` (Open Food Facts)
OTHER_BARCODE = "5901234123457"  # nie ma go w OFF: własny produkt z kodem
DAY = f"/api/diary/{TODAY}"
SUPPLEMENTS = f"/api/supplements/day/{TODAY}"
PROFILE = {
    "sex": "male", "birth_date": "1998-05-10", "height_cm": 180, "weight_kg": 70,
    "lifestyle": "sitting", "steps_per_day": 3000, "strength_sessions_week": 4,
    "strength_minutes": 75, "goal": "lose", "pace_kg_week": 0.5,
}  # fmt: skip
OATS = FdcFood(
    2346396,
    "Oats, whole grain, rolled",
    "Foundation",
    379,
    {"calcium": 52.0, "vit_c": 1.0},
)


class OatsFdc:
    def search(self, query, **_):
        return [OATS]

    def food(self, fdc_id):
        return OATS


@pytest.fixture
def usda(owner):
    owner.app.dependency_overrides[get_fdc_client] = OatsFdc


def custom(client, name="Domowy obiad", client_id=None, **extra):
    body = {"name": name, "unit": "g", "per_100": {"kcal": 200, "protein_g": 10}, **extra}
    return client.put(f"/api/foods/custom/{client_id or uuid.uuid4()}", json=body)


def product(client, **kwargs) -> int:
    response = custom(client, **kwargs)
    assert response.status_code == 200, response.text
    return response.json()["id"]


def scanned(client) -> int:
    response = client.get(f"/api/foods/barcode/{BARCODE}")
    assert response.status_code == 200, response.text
    return response.json()["id"]


def put_entry(client, entry_id=None, **body):
    full = {"date": TODAY, "meal_slot": "lunch", "amount": 100, **body}
    return client.put(f"/api/diary/entries/{entry_id or uuid.uuid4()}", json=full)


def eat(client, food_id: int, **body) -> str:
    response = put_entry(client, food_id=food_id, **body)
    assert response.status_code == 200, response.text
    return response.json()["id"]


def guess(client, name="Pączek", kcal=400, **body):
    """Wpis z szacunkiem AI: serwer zakłada z niego produkt."""
    data = {"name": name, "per_100": {"kcal": kcal}}
    return put_entry(client, estimate=data, source="text", **body)


def found(client, query: str) -> list[int]:
    return [f["id"] for f in client.get("/api/foods/search", params={"q": query}).json()["foods"]]


def star(client, food_id: int, favorite=True) -> int:
    return client.put(f"/api/foods/{food_id}/favorite", json={"favorite": favorite}).status_code


def entry_ids(client) -> list[str]:
    return [e["id"] for e in client.get(DAY).json()["entries"]]


# ====================================================================== dziennik


def test_diary_reads_are_per_account(owner, friend, db_factory):
    dish = {"dish_id": str(uuid.uuid4()), "dish_name": "Danie"}
    eat(owner, product(owner, name="Sekretny obiad"), amount=300, **dish)
    coffee = owner.get("/api/foods/caffeine-sources").json()[0]["food"]
    eat(owner, coffee["id"], meal_slot="drinks", amount=333)

    day = friend.get(DAY).json()
    assert (day["entries"], day["totals"]["kcal"], day["fluids_ml"]) == ([], 0, 0)
    assert day["caffeine"]["total_mg"] == 0
    assert friend.get(f"/api/diary/recent-meals/{TODAY}").json() == []
    assert friend.get(f"/api/diary/month/{TODAY[:7]}").json() == []
    week = friend.get(f"/api/diary/week/{TODAY}").json()
    assert (week["logged_days"], week["average"]) == (0, None)
    assert friend.get(f"/api/diary/week/{TODAY}/gaps").json() == {
        "foods": [],
        "share_without_food": 0,
    }
    assert friend.get("/api/foods/recent").json() == []
    drinks = friend.get("/api/foods/drinks").json()
    assert [(d["food"]["name"], d["last_amount"]) for d in drinks] == [("Woda", None)]
    # Kawa jest wspólna, ale podpowiedź ilości to typowa porcja, nie ostatnia ilość właściciela.
    sources = friend.get("/api/foods/caffeine-sources").json()
    assert [s["amount"] for s in sources] == [d.amount_ml for d in BUILTIN_DRINKS]

    before = rows(db_factory, MealEntry)
    mine = eat(friend, coffee["id"], meal_slot="drinks", amount=100)
    assert entry_ids(friend) == [mine]
    assert friend.get(DAY).json()["caffeine"]["total_mg"] == pytest.approx(40)
    assert owner.get(DAY).json()["caffeine"]["total_mg"] == pytest.approx(133.2)
    assert owner.get(DAY).json()["fluids_ml"] == 333
    assert owner.get("/api/foods/drinks").json()[1]["last_amount"] == 333
    assert owner.get("/api/foods/caffeine-sources").json()[0]["amount"] == 333
    assert len(owner.get("/api/foods/recent").json()) == 2
    assert len(owner.get(f"/api/diary/recent-meals/{TODAY}").json()) == 2
    assert owned(db_factory, MealEntry, OWNER) == before


def test_tdee_uses_only_own_diary(owner, friend, db_factory, monkeypatch):
    monkeypatch.setattr("app.api.profile._today", lambda settings: dt.date(2026, 10, 28))
    food_id = scanned(owner)
    for client, user_id in ((owner, OWNER), (friend, FRIEND)):
        assert client.put("/api/profile", json=PROFILE).status_code == 200
        add(db_factory, *(sample(user_id, day=d, value=80.0) for d in range(1, 29)))
    for day in range(1, 28):
        eat(owner, food_id, date=f"2026-10-{day:02d}", amount=2500)
    measured = owner.get("/api/profile").json()["measured"]
    assert measured["food_days"] == 27 and measured["tdee_kcal"] is not None
    measured = friend.get("/api/profile").json()["measured"]
    assert (measured["food_days"], measured["tdee_kcal"]) == (0, None)
    assert measured["weight_days"] == 28  # waga jest, brakuje tylko własnego dziennika


def test_foreign_entry_is_404_and_untouched(owner, friend, db_factory):
    shared, private = scanned(owner), product(owner)
    entries = [eat(owner, shared), eat(owner, private)]
    own_food = product(friend)
    before = rows(db_factory, MealEntry)
    for entry_id in entries:
        for body in ({}, {"food_id": shared}, {"food_id": own_food}, {"copy_of": entry_id}):
            response = put_entry(friend, entry_id, amount=1, date="2026-10-27", **body)
            assert response.status_code == 404, body
        assert guess(friend, entry_id=entry_id).status_code == 404
        assert friend.delete(f"/api/diary/entries/{entry_id}").status_code == 404
    assert rows(db_factory, MealEntry) == before
    assert "ai" not in {f["origin"] for f in rows(db_factory, Food)}  # bez śladu po szacunku

    mine = eat(friend, shared)
    for _ in range(2):  # powtórka z kolejki offline
        assert friend.delete(f"/api/diary/entries/{mine}").status_code == 204
    assert rows(db_factory, MealEntry) == before


def test_copy_and_food_of_another_account_are_404(owner, friend, db_factory):
    private = product(owner)
    original = eat(owner, private)
    before = rows(db_factory, MealEntry)
    assert put_entry(friend, copy_of=original, source="copy").status_code == 404
    assert put_entry(friend, food_id=private).status_code == 404
    mine = eat(friend, scanned(friend))
    assert put_entry(friend, mine, food_id=private).status_code == 404  # podmiana produktu
    assert friend.delete(f"/api/diary/entries/{mine}").status_code == 204
    assert rows(db_factory, MealEntry) == before
    assert put_entry(owner, copy_of=original, source="copy").status_code == 200


# ====================================================================== produkty


def test_shared_catalog_is_visible_to_both(owner, friend, usda, db_factory):
    """OFF, kod kreskowy, USDA i produkty wbudowane: jeden wiersz dla wszystkich kont."""
    body = {"name": "Baton z kodem", "unit": "g", "per_100": {"kcal": 450}}
    with_code = owner.put(f"/api/foods/barcode/{OTHER_BARCODE}", json=body).json()["id"]
    generic = owner.put(f"/api/foods/generic/{OATS.fdc_id}", json={"name": "Płatki"}).json()["id"]
    water = owner.get("/api/foods/drinks").json()[0]["food"]["id"]
    builtin = [s["food"]["id"] for s in owner.get("/api/foods/caffeine-sources").json()]
    shared = [scanned(owner), with_code, generic, water, *builtin]
    assert {f["owner_id"] for f in rows(db_factory, Food)} == {None}

    for food_id in shared:
        assert friend.get(f"/api/foods/{food_id}").status_code == 200, food_id
        eat(friend, food_id)
    assert found(friend, "baton") == [with_code] and found(friend, "kawa") == [builtin[0]]
    assert friend.get(f"/api/foods/barcode/{OTHER_BARCODE}").json()["id"] == with_code
    assert friend.put(f"/api/foods/barcode/{OTHER_BARCODE}", json=body).json()["id"] == with_code
    assert friend.put(f"/api/foods/generic/{OATS.fdc_id}", json={"name": "x"}).json()["id"] == (
        generic
    )
    assert friend.get("/api/foods/drinks").json()[0]["food"]["id"] == water
    assert len(rows(db_factory, Food)) == len(shared)  # bez drugich egzemplarzy


def test_private_food_does_not_exist_for_others(owner, friend, usda, label_ai, db_factory):
    guess(owner, name="Zupa sekretna")
    private = [
        product(owner, name="Obiad sekretny"),
        product(owner, name="Etykieta sekretna", origin="ai_label"),
        owner.get("/api/foods/recent").json()[0]["food"]["id"],
    ]
    assert {f["owner_id"] for f in rows(db_factory, Food)} == {OWNER}
    before = (rows(db_factory, Food), rows(db_factory, FoodNutrient))
    label_ai.outcomes = [{"query_en": "Oats"}] * 10

    update = {"name": "Podmiana", "unit": "g", "per_100": {"kcal": 1}, "caffeine_mg": 5}
    for food_id in (*private, 9999):
        path = f"/api/foods/{food_id}"
        for method, url, body in (
            ("GET", path, None),
            ("PUT", path, update),
            ("POST", f"{path}/verify", None),
            ("PUT", f"{path}/favorite", {"favorite": True}),
            ("GET", f"{path}/fdc", None),
            ("PUT", f"{path}/fdc", {"fdc_id": OATS.fdc_id}),
            ("DELETE", f"{path}/fdc", None),
            ("POST", f"{path}/micros/backfill", None),
        ):
            response = friend.request(method, url, json=body)
            assert response.status_code == 404, (method, url)
            assert response.json()["detail"] == "Nie ma takiego produktu."  # jak nieistniejący
        assert put_entry(friend, food_id=food_id).status_code == 404
        meal = {"name": "Zestaw", "items": [{"food_id": food_id, "amount": 1}]}
        assert friend.put(f"/api/meals/{uuid.uuid4()}", json=meal).status_code == 404
    assert found(friend, "sekret") == [] and set(found(owner, "sekret")) == set(private)
    assert (rows(db_factory, Food), rows(db_factory, FoodNutrient)) == before
    for model in (UserFoodFavorite, MealTemplate):
        assert rows(db_factory, model) == []
    assert label_ai.calls == []  # nazwa cudzego produktu nie poszła do modelu


def test_custom_id_taken_by_another_account_or_builtin_is_404(owner, friend, db_factory):
    owner.get("/api/foods/drinks")  # zakłada wodę
    owner.get("/api/foods/caffeine-sources")
    client_id = uuid.uuid4()
    product(owner, client_id=client_id)
    before = rows(db_factory, Food)
    builtin = [WATER_CLIENT_ID, *(d.client_id for d in BUILTIN_DRINKS)]
    for taken in (client_id, *builtin):
        assert custom(friend, name="Podmiana", client_id=taken).status_code == 404
    for taken in builtin:  # właściciel też nie nadpisze produktu wspólnego tą drogą
        assert custom(owner, name="Podmiana", client_id=taken).status_code == 404
    assert rows(db_factory, Food) == before

    mine = uuid.uuid4()
    first = product(friend, client_id=mine)
    assert product(friend, name="Poprawka", client_id=mine) == first  # powtórka poprawia


def test_favorites_are_per_account(owner, friend, db_factory):
    shared, private = scanned(owner), product(owner)
    for _ in range(2):  # stan, nie przełącznik: powtórka nie dubluje i nie zmienia daty
        assert star(owner, shared) == star(owner, private) == 200
    before = rows(db_factory, UserFoodFavorite)
    assert len(before) == 2

    def stars(client) -> list[int]:
        return [f["id"] for f in client.get("/api/foods/favorites").json()]

    assert stars(owner) == [private, shared] and stars(friend) == []  # od najnowszego
    assert friend.get(f"/api/foods/{shared}").json()["favorite"] is False
    listed = friend.get("/api/foods/search", params={"q": "serek"}).json()["foods"]
    assert [f["favorite"] for f in listed] == [False]
    assert star(friend, shared, False) == 200  # zdjęcie gwiazdki, której się nie ma
    assert rows(db_factory, UserFoodFavorite) == before

    assert star(friend, shared) == 200
    assert stars(friend) == [shared]
    assert star(owner, shared, False) == 200
    assert stars(owner) == [private] and stars(friend) == [shared]
    assert owner.get(f"/api/foods/{shared}").json()["favorite"] is False
    assert friend.get(f"/api/foods/{shared}").json()["favorite"] is True


def test_search_ranking_uses_own_history(owner, friend, db_factory):
    shared = scanned(owner)
    private = product(owner, name="Zupa", brand="Marka sekretna")
    for food_id in (shared, shared, private):
        eat(owner, food_id)
    star(owner, shared)
    with db_factory() as db:
        mine = {c.id: (c.uses, c.favorite) for c in repo.search_candidates(db, OWNER)}
        theirs = {c.id: (c.uses, c.favorite) for c in repo.search_candidates(db, FRIEND)}
        assert mine == {shared: (2, True), private: (1, False)}
        assert theirs == {shared: (0, False)}
        assert set(repo.eaten_brands(db, OWNER)) == {"Testowa", "Marka sekretna"}
        assert repo.eaten_brands(db, FRIEND) == []
    star(friend, shared)
    with db_factory() as db:
        assert repo.eaten_brands(db, FRIEND) == ["Testowa"]


def test_same_estimate_name_makes_separate_products(owner, friend, db_factory):
    mine = guess(owner, kcal=400).json()
    theirs = guess(friend, kcal=100).json()
    assert mine["food_id"] != theirs["food_id"]
    assert guess(friend, kcal=150).json()["food_id"] == theirs["food_id"]  # własny: odświeżony
    kcal = {f["owner_id"]: f["kcal"] for f in rows(db_factory, Food)}
    assert kcal == {OWNER: 400, FRIEND: 150}


def test_ai_draft_matches_only_visible_products(owner, friend, label_ai):
    private = product(owner, name="Zupa pomidorowa")
    label_ai.outcomes = [estimate(item("Zupa pomidorowa", grams=300))] * 2
    drafts = [
        client.post("/api/ai/meal/text", json={"text": "zupa"}).json()["items"][0]
        for client in (owner, friend)
    ]
    assert drafts[0]["match"]["id"] == private
    assert drafts[1]["match"] is None and drafts[1]["candidates"] == []


def micros_by_account(db_factory) -> dict[int, set[str]]:
    return {e["user_id"]: set(e["micros"] or {}) for e in rows(db_factory, MealEntry)}


@pytest.mark.parametrize("how", ["choose", "backfill", "edit", "autofill", "settled"])
def test_shared_product_never_fills_entries_of_others(
    owner, friend, usda, label_ai, db_factory, how
):
    """Wspólny produkt uzupełnia tylko wpisy zalogowanego konta, każdą z dróg."""
    body = {"name": "Oats", "unit": "g", "per_100": {"kcal": 372}}
    food_id = owner.put(f"/api/foods/barcode/{OTHER_BARCODE}", json=body).json()["id"]
    eat(owner, food_id)
    eat(friend, food_id)
    assert micros_by_account(db_factory) == {OWNER: set(), FRIEND: set()}
    label_ai.outcomes = [{"query_en": "Oats, whole grain, rolled"}]
    if how in ("backfill", "settled"):  # produkt ma już witaminy, brakuje ich tylko we wpisach
        with db_factory() as db:
            micros_fill.apply_record(db, db.get(Food, food_id), OATS)
            nutrients = {"calcium": (50.0, "label"), "vit_c": (1.0, "label")}
            repo.set_food_micros(db, db.get(Food, food_id), nutrients, OATS.fdc_id, "Oats")
    if how == "settled":
        with db_factory() as db:
            food = db.get(Food, food_id)
            assert micros_fill.backfill_entries(db, food, FRIEND) == 1
            assert micros_fill.backfill_entries(db, food, FRIEND) == 0
    else:
        method, path, payload = {
            "choose": ("PUT", f"/api/foods/{food_id}/fdc", {"fdc_id": OATS.fdc_id}),
            "backfill": ("POST", f"/api/foods/{food_id}/micros/backfill", None),
            "edit": ("PUT", f"/api/foods/{food_id}", {**body, "caffeine_mg": 32}),
            "autofill": ("POST", f"/api/diary/week/{TODAY}/autofill", None),
        }[how]
        assert friend.request(method, path, json=payload).status_code == 200
    filled = micros_by_account(db_factory)
    assert filled[FRIEND] and filled[OWNER] == set()


# ====================================================================== zapisane posiłki


def test_meals_are_per_account(owner, friend, db_factory):
    food_id = scanned(owner)
    meal_id = uuid.uuid4()
    path = f"/api/meals/{meal_id}"
    meal = {"name": "Śniadanie", "items": [{"food_id": food_id, "amount": 60}], "as_dish": True}
    assert owner.put(path, json=meal).status_code == 204
    assert owner.put(f"{path}/favorite", json={"favorite": True}).status_code == 204
    before = (rows(db_factory, MealTemplate), rows(db_factory, MealTemplateItem))

    assert friend.get("/api/meals").json() == []
    foreign = {"name": "Podmiana", "items": [{"food_id": food_id, "amount": 1}]}
    assert friend.put(path, json=foreign).status_code == 404
    assert friend.put(f"{path}/favorite", json={"favorite": False}).status_code == 404
    assert friend.delete(path).status_code == 404
    assert (rows(db_factory, MealTemplate), rows(db_factory, MealTemplateItem)) == before

    mine = f"/api/meals/{uuid.uuid4()}"
    assert friend.put(mine, json=foreign).status_code == 204
    assert [m["name"] for m in friend.get("/api/meals").json()] == ["Podmiana"]
    assert [m["name"] for m in owner.get("/api/meals").json()] == ["Śniadanie"]
    for _ in range(2):  # powtórka z kolejki offline
        assert friend.delete(mine).status_code == 204
    assert (rows(db_factory, MealTemplate), rows(db_factory, MealTemplateItem)) == before


def test_meal_from_entries_takes_only_own_entries(owner, friend, db_factory):
    shared = scanned(owner)
    foreign, mine = eat(owner, shared), eat(friend, shared)
    for ids in ([foreign], [mine, foreign]):
        body = {"name": "Z wpisów", "entry_ids": ids}
        response = friend.put(f"/api/meals/{uuid.uuid4()}", json=body)
        assert response.status_code == 404
        assert mine not in response.json()["detail"]
    assert rows(db_factory, MealTemplate) == []
    body = {"name": "Z wpisów", "entry_ids": [mine]}
    assert friend.put(f"/api/meals/{uuid.uuid4()}", json=body).status_code == 204


# ====================================================================== suplementy


def supplement(client, name="Witamina C", supplement_id=None, **extra) -> str:
    supplement_id = str(supplement_id or uuid.uuid4())
    micros = [{"nutrient_id": "vit_c", "amount": 700, "unit": "mg"}]
    body = {"name": name, "micros": micros, **extra}
    response = client.put(f"/api/supplements/{supplement_id}", json=body)
    assert response.status_code == 204, response.text
    return supplement_id


def take(client, *ids, day=TODAY) -> int:
    return client.put(f"/api/supplements/day/{day}", json={"taken_ids": list(ids)}).status_code


def vit_c(client) -> float:
    week = client.get(f"/api/diary/week/{TODAY}").json()
    return next(m["supplement_amount"] for m in week["micros"] if m["nutrient_id"] == "vit_c")


def test_supplements_and_intakes_are_per_account(owner, friend, db_factory):
    regular = supplement(owner)
    once = supplement(owner, name="Jednorazowy", only_on=TODAY)  # od razu odhaczony
    assert take(owner, regular, once) == 204
    assert take(owner, regular, day="2026-10-27") == 204
    before = rows(db_factory, SupplementIntake)
    assert len(before) == 3

    for day in (TODAY, "2026-10-29"):  # następnego dnia jednorazowy jest w „ostatnich”
        shown = friend.get(f"/api/supplements/day/{day}").json()
        assert shown["supplements"] == shown["recent_once"] == shown["yesterday_ids"] == []
    assert vit_c(owner) == pytest.approx(300) and vit_c(friend) == 0  # 3 dawki po 700 na 7 dni

    mine = supplement(friend)
    # Każdy zapis dnia u drugiego konta: odhaczenie, „To co wczoraj" i odznaczenie wszystkiego.
    assert take(friend, mine) == 204
    assert friend.post(f"{SUPPLEMENTS}/as-yesterday").status_code == 204
    assert friend.get(SUPPLEMENTS).json()["taken_ids"] == [mine]
    assert vit_c(friend) == pytest.approx(100)
    assert take(friend) == 204
    assert rows(db_factory, SupplementIntake) == before
    assert set(owner.get(SUPPLEMENTS).json()["taken_ids"]) == {regular, once}
    assert take(friend, regular) == 404 and take(friend, mine, once) == 404
    assert rows(db_factory, SupplementIntake) == before


def test_foreign_supplement_is_404_and_untouched(owner, friend, db_factory):
    ids = [supplement(owner), supplement(owner, name="Jednorazowy", only_on=TODAY)]
    tables = (Supplement, SupplementNutrient, SupplementIntake)
    before = [rows(db_factory, model) for model in tables]
    for supplement_id in ids:
        path = f"/api/supplements/{supplement_id}"
        assert friend.put(path, json={"name": "Podmiana"}).status_code == 404
        assert friend.delete(path).status_code == 404
    assert [rows(db_factory, model) for model in tables] == before
    mine = supplement(friend)
    for _ in range(2):  # powtórka z kolejki offline
        assert friend.delete(f"/api/supplements/{mine}").status_code == 204


# ====================================================================== cele i profil


def test_targets_are_per_account(owner, friend, db_factory):
    path = f"/api/targets/{TODAY}"
    assert owner.put("/api/targets/2026-10-01", json={"goals": {"kcal": 2500}}).status_code == 200
    assert owner.put(path, json={"goals": {"kcal": 2300}}).status_code == 200
    before = rows(db_factory, DailyTarget)
    empty = friend.get(path).json()
    assert empty["date_from"] is None and set(empty["goals"].values()) == {None}

    assert friend.put(path, json={"goals": {"kcal": 1800}}).status_code == 200  # ta sama data
    assert friend.get(path).json()["goals"]["kcal"] == 1800
    assert friend.get("/api/targets/2026-10-10").json()["date_from"] is None
    assert owner.get(path).json()["goals"]["kcal"] == 2300
    assert owner.get("/api/targets/2026-10-10").json()["goals"]["kcal"] == 2500
    assert owned(db_factory, DailyTarget, OWNER) == before


def test_profile_is_per_account_also_for_fluids(owner, friend, db_factory):
    assert owner.put("/api/profile", json=PROFILE).status_code == 200
    before = rows(db_factory, UserProfile)
    fluid = f"/api/diary/fluid-goal/{TODAY}"
    assert friend.get("/api/profile").json()["profile"] is None
    assert friend.get(fluid).json()["body_kg"] is None  # bez masy ciała z cudzego Profilu
    mine = {**PROFILE, "sex": "female", "weight_kg": 60, "goal": "gain", "pace_kg_week": 0.25}
    assert friend.put("/api/profile", json=mine).status_code == 200
    assert friend.get("/api/profile").json()["profile"]["weight_kg"] == 60
    assert owner.get("/api/profile").json()["profile"]["weight_kg"] == 70
    assert friend.get(fluid).json()["body_kg"] == 60 and owner.get(fluid).json()["body_kg"] == 70
    assert owned(db_factory, UserProfile, OWNER) == before


def test_coach_reads_only_own_diet(owner, friend, db_factory, monkeypatch):
    """Dziennik, cele, tempo z Profilu, suplementy i napoje w faktach Coacha."""
    from app.api import coach

    seen = []
    build = coach.core.week_facts
    monkeypatch.setattr(coach.core, "week_facts", lambda data: seen.append(data) or build(data))
    food_id = scanned(owner)
    for day in range(20, 29):
        eat(owner, food_id, date=f"2026-10-{day}", amount=2000)
        eat(owner, food_id, date=f"2026-10-{day}", amount=1500, meal_slot="drinks")
    owner.put("/api/targets/2026-10-01", json={"goals": {"kcal": 2500}})
    owner.put("/api/profile", json=PROFILE)
    take(owner, supplement(owner))
    for client in (owner, friend):
        assert client.get(f"/api/coach/week/{TODAY}").status_code == 200
    mine, theirs = seen
    assert any(d.entries for d in mine.days) and mine.pace_kg_week == pytest.approx(-0.5)
    assert mine.days[-1].goals["kcal"] == 2500 and mine.fluids and mine.fluid_goals
    assert any(m.percent_rda for m in mine.micros)
    assert not any(d.entries or d.goals for d in theirs.days)
    assert theirs.pace_kg_week is None
    assert not any(m.percent_rda for m in theirs.micros)
    assert theirs.fluids == {} and theirs.fluid_goals == {}
    assert friend.get(f"/api/coach/week/{TODAY}").json()["facts"] == []


# ====================================================================== całość


def fill_account(client, db_factory, user_id: int, mark: str) -> None:
    """Dane w każdej tabeli diety, z wpisem ze zdjęcia (`ai_run_id`) i prywatnym produktem."""
    with db_factory() as db:
        run = AiRun(user_id=user_id, task="meal_photo", provider="g", model="m", status="ok")
        db.add(run)
        db.commit()
        run_id = run.id
    private = product(client, name=f"{mark} produkt", brand=f"{mark} marka", caffeine_mg=10)
    entries = [
        guess(client, name=f"{mark} szacunek", ai_run_id=run_id).json()["id"],
        eat(client, private, ai_run_id=run_id, source="photo"),
        eat(client, scanned(client), meal_slot="drinks", dish_id=str(uuid.uuid4()),
            dish_name=f"{mark} danie"),
    ]  # fmt: skip
    star(client, private)
    star(client, scanned(client))
    meal = {"name": f"{mark} posiłek", "entry_ids": entries}
    assert client.put(f"/api/meals/{uuid.uuid4()}", json=meal).status_code == 204
    extras = [{"name": f"{mark} składnik", "amount": 1, "unit": "g"}]
    take(client, supplement(client, name=f"{mark} suplement", extras=extras))
    supplement(client, name=f"{mark} jednorazowy", only_on="2026-10-27")
    client.put(f"/api/targets/{TODAY}", json={"goals": {"kcal": 2500 + user_id}})
    client.put("/api/profile", json={**PROFILE, "weight_kg": 70 + user_id})


def test_repo_filters_stand_on_their_own(owner, friend, db_factory):
    """Druga linia obrony: filtry, których przez API nie widać, bo chroni też drugi filtr."""
    private = product(owner, name="Zupa", brand="Marka sekretna")
    taken = uuid.UUID(supplement(owner))
    take(owner, str(taken))
    day = dt.date.fromisoformat(TODAY)
    # Wiersz, którego API nie wpuści: gwiazdka przy cudzym prywatnym produkcie.
    add(db_factory, UserFoodFavorite(user_id=FRIEND, food_id=private))
    with db_factory() as db:
        assert repo.supplement_intakes_between(db, OWNER, day, day) == [taken]
        assert repo.supplement_intakes_between(db, FRIEND, day, day) == []
        assert set(repo.supplement_doses(db, OWNER)) == {taken}
        assert repo.supplement_doses(db, FRIEND) == {}
        assert repo.favorite_foods(db, FRIEND) == []
        assert repo.eaten_brands(db, FRIEND) == []


OWNED = (AiRun, MealEntry, UserFoodFavorite, MealTemplate, Supplement, DailyTarget, UserProfile)


def test_no_read_endpoint_shows_another_account(owner, friend, usda, label_ai, db_factory):
    """Każdy GET z API: znacznik z nazw właściciela nie pojawia się u drugiego konta."""
    label_ai.outcomes = [ProviderUnavailable("awaria")] * 500
    fill_account(owner, db_factory, OWNER, "SEKRET")
    values = {
        "day": TODAY, "end": TODAY, "date": TODAY, "month": TODAY[:7], "scope": "week",
        "barcode": BARCODE, "week_index": "0",
    }  # fmt: skip
    queries = {"q": "sekret", "today": TODAY}
    foods = [f["id"] for f in rows(db_factory, Food)]
    leaking, called = set(), 0
    for path, methods in owner.app.openapi()["paths"].items():
        if "get" not in methods or path.startswith("/api/auth"):
            continue
        for food_id in foods if "{food_id}" in path else [0]:
            url = re.sub(r"\{(\w+)\}", lambda m: values.get(m[1], str(food_id)), path)  # noqa: B023
            called += 1
            assert "SEKRET" not in friend.get(url, params=queries).text, url
            if "SEKRET" in owner.get(url, params=queries).text:
                leaking.add(path)
    assert called > 40
    # Kontrola samego testu: u właściciela znacznik widać tam, gdzie powinien być.
    assert {
        "/api/diary/{day}", "/api/diary/recent-meals/{day}", "/api/foods/recent",
        "/api/foods/favorites", "/api/foods/search", "/api/foods/caffeine-sources",
        "/api/foods/{food_id}", "/api/meals", "/api/supplements/day/{day}",
    } <= leaking  # fmt: skip


def test_deleting_an_account_with_photo_entries(owner, friend, db_factory):
    """Klucze obce: konto #2 z pełnymi danymi znika bez błędu, dane konta #1 zostają."""
    fill_account(owner, db_factory, OWNER, "A")
    children = (MealTemplateItem, SupplementIntake, SupplementNutrient, FoodNutrient)
    before = {model: rows(db_factory, model) for model in (*OWNED, *children, Food)}
    fill_account(friend, db_factory, FRIEND, "B")
    assert all(owned(db_factory, model, FRIEND) for model in OWNED)
    with db_factory() as db:
        assert db.execute(text("PRAGMA foreign_keys")).scalar() == 1
        db.execute(text("DELETE FROM app_user WHERE id = 2"))
        db.commit()
        assert db.execute(text("PRAGMA foreign_key_check")).all() == []
        assert db.scalar(select(func.count()).select_from(AppUser)) == 1
        code = db.scalars(select(InviteCode)).one()
        assert code.used_by is None and code.used_at is not None  # kod zostaje zużyty
    for model, kept in before.items():
        assert rows(db_factory, model) == kept, model.__tablename__


def test_deleting_an_ai_run_keeps_the_entry(owner, db_factory):
    fill_account(owner, db_factory, OWNER, "A")
    entries = rows(db_factory, MealEntry)
    assert sum(e["ai_run_id"] is not None for e in entries) == 2
    with db_factory() as db:
        db.execute(text("DELETE FROM ai_run"))
        db.commit()
    expected = [{**e, "ai_run_id": None} for e in entries]
    key = lambda e: json.dumps(e, default=str, sort_keys=True)  # noqa: E731
    assert rows(db_factory, MealEntry) == sorted(expected, key=key)
