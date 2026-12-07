"""Płyny w ciągu dnia (08.12.2026): kafelek „Płyny” na dole Diety.

Napój to zwykły wpis dziennika w posiłku `drinks` („Napoje”), więc kalorie napoju liczą się
do sumy dnia tak samo jak jedzenie, a zapis działa bez sieci jak każdy wpis. Ten moduł liczy
tylko to, czego dziennik jeszcze nie ma: ilość wypitych płynów i listę napojów do wyboru.
"""

import uuid
from collections.abc import Iterable, Mapping

DRINKS_SLOT = "drinks"

# Woda jest stałym produktem zakładanym przez serwer przy pierwszym otwarciu kafelka.
# Stały identyfikator (`food.client_id`) sprawia, że powtórka nie tworzy drugiej wody.
WATER_CLIENT_ID = uuid.UUID("5f0c1a52-6b1e-4f43-9d0e-77a7e1f0d001")
WATER_NAME = "Woda"
# Na 100 ml, woda z kranu z tabel USDA (SR Legacy 14411): bez energii i makroskładników,
# sód 4 mg, czyli sól 0,01 g. Woda mineralna bywa bardziej słona; można dodać własną.
WATER_PER_100: dict[str, float] = {
    "kcal": 0.0,
    "protein_g": 0.0,
    "fat_g": 0.0,
    "sat_fat_g": 0.0,
    "carbs_g": 0.0,
    "sugars_g": 0.0,
    "fiber_g": 0.0,
    "salt_g": 0.01,
}

RECENT_DRINKS_LIMIT = 8


def fluids_ml(entries: Iterable[Mapping]) -> float:
    """Wypite płyny: suma ilości wpisów z „Napojów”. Wpis ma klucze `meal_slot` i `amount`.

    Napój zapisany w gramach (produkt z etykietą na 100 g) liczy się jak mililitry: napoje
    mają gęstość bliską wodzie. Napoje dopisane do posiłków (np. kawa przy śniadaniu) się
    nie liczą: kafelek pokazuje to, co dodano do „Napojów”.
    """
    return float(sum(e["amount"] for e in entries if e["meal_slot"] == DRINKS_SLOT))


def recent_drinks(
    entries: Iterable[Mapping], water_id: int, limit: int = RECENT_DRINKS_LIMIT
) -> list[tuple[int, float | None]]:
    """Napoje do wyboru w kafelku: (produkt, ilość z ostatniego razu).

    Woda zawsze pierwsza (bez historii: ilość `None`), potem pozostałe napoje od ostatnio
    pitego, każdy raz. Wpisy mają klucze `food_id` i `amount` i są od najnowszego.
    """
    last: dict[int, float | None] = {water_id: None}
    for entry in entries:
        food_id = entry["food_id"]
        if food_id is None:
            continue
        if food_id == water_id:
            if last[water_id] is None:
                last[water_id] = entry["amount"]
            continue
        if food_id not in last and len(last) < limit:
            last[food_id] = entry["amount"]
    return list(last.items())
