"""Płyny w ciągu dnia (08.12.2026): kafelek „Płyny” na dole Diety.

Napój to zwykły wpis dziennika w posiłku `drinks` („Napoje”), więc kalorie napoju liczą się
do sumy dnia tak samo jak jedzenie, a zapis działa bez sieci jak każdy wpis. Ten moduł liczy
tylko to, czego dziennik jeszcze nie ma: ilość wypitych płynów i listę napojów do wyboru.
"""

import datetime as dt
import math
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

# Cel płynów (08.12.2026), [ZAŁOŻENIE]: 35 ml na kg masy ciała, popularna reguła 30–35 ml/kg.
# Liczą się napoje, nie woda z jedzenia. Upał zwiększa potrzebę; to punkt odniesienia,
# nie zalecenie. W tygodniu startowym celu nie ma: płyny są w szablonie użytkownika
# (AGENTS.md, zasada 9).
GOAL_ML_PER_KG = 35.0
GOAL_STEP_ML = 100.0
# Dzień treningowy (08.12.2026, decyzja właściciela: inna potrzeba niż w dzień wolny),
# [ZAŁOŻENIE]: do celu dochodzi 500 ml na godzinę treningu z planu. To dolna granica
# zwykłych zaleceń uzupełniania potu (ok. 0,5–1 l na godzinę wysiłku); trening siłowy
# poci mniej niż bieg. Sesja bez czasu w planie liczy się jak godzina.
TRAINING_ML_PER_HOUR = 500.0
TRAINING_STEP_ML = 50.0
DEFAULT_SESSION_MINUTES = 60


def _round_to(value: float, step: float) -> float:
    """Zaokrąglenie do kroku, połówka w górę (`round` w Pythonie idzie do parzystej)."""
    return math.floor(value / step + 0.5) * step


def training_extra_ml(minutes: Iterable[int | float | None]) -> float:
    """Dodatek na treningi dnia: 500 ml na godzinę każdej sesji (bez czasu: godzina),
    zaokrąglony do 50 ml (85 min -> 700 ml)."""
    total = sum(m if m and m > 0 else DEFAULT_SESSION_MINUTES for m in minutes)
    return _round_to(total / 60 * TRAINING_ML_PER_HOUR, TRAINING_STEP_ML)


def fluid_goal_ml(body_kg: float, extra_ml: float = 0.0) -> float:
    """Cel płynów z masy ciała i dodatku na trening, zaokrąglony do 100 ml.

    86,4 kg bez treningu -> 3000 ml; z treningiem 90 min (+750 ml) -> 3800 ml.
    """
    return _round_to(body_kg * GOAL_ML_PER_KG + extra_ml, GOAL_STEP_ML)


def meet_week_days_before(day: dt.date, meet: dt.date | None, last_days: int) -> int | None:
    """Ile dni przed startem jest `day`, gdy należy do tygodnia startowego; inaczej None."""
    if meet is None:
        return None
    before = (meet - day).days
    return before if 0 <= before <= last_days else None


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
