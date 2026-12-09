"""Kofeina dnia (08.12.2026): z napojów i jedzenia oraz z tabletek.

Kofeina produktu jest składnikiem w słowniku (`caffeine`, mg na 100 g lub 100 ml), więc wpis
dziennika zamraża ją w `micros` jak witaminy. Tabletki to osobne dawki z godziną wzięcia.
Granice są informacją z opinii EFSA, a nie zaleceniem dawki.
"""

import datetime as dt
import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

CAFFEINE = "caffeine"

# EFSA, Scientific Opinion on the safety of caffeine (EFSA Journal 2015;13(5):4102), zdrowi
# dorośli poza ciążą: do 400 mg dziennie i do 200 mg naraz bez obaw o bezpieczeństwo.
# Ta sama opinia: 100 mg blisko snu może wydłużyć zasypianie i skrócić sen.
DAILY_LIMIT_MG = 400.0
SINGLE_DOSE_MG = 200.0
# Granica literówki dla jednej wpisanej dawki (tabletki mają zwykle 100–200 mg).
DOSE_MAX_MG = 1_000.0
DEFAULT_DOSE_NAME = "Tabletka z kofeiną"


def entry_caffeine(micros: Mapping | None) -> float | None:
    """Kofeina wpisu w mg z zamrożonych `micros`; None, gdy produkt jej nie ma (brak danych)."""
    micro = (micros or {}).get(CAFFEINE)
    if not micro or micro.get("amount") is None:
        return None
    return float(micro["amount"])


@dataclass(frozen=True)
class CaffeineDay:
    total_mg: float
    last_at: dt.datetime | None  # ostatnia kofeina: dawka z godziną albo wpis z kofeiną
    over_single: bool  # któraś dawka (tabletka albo wpis) ponad 200 mg naraz


def caffeine_day(
    entries: Iterable[Mapping], doses: Iterable[Mapping], day: dt.date, zone: dt.tzinfo
) -> CaffeineDay:
    """Suma dnia i godzina ostatniej kofeiny.

    Wpis ma `caffeine_mg` (None = brak danych, nie liczy się) i `created_at` (godzina dodania
    do dziennika). Godzina wpisu mówi, kiedy wypito napój, tylko gdy dodano go tego samego
    dnia: kawa dopisana do wczoraj liczy się do sumy, ale nie do „ostatniej kofeiny”.
    Dawka ma `mg` i `taken_at` (godzina wzięcia, wpisana wprost).
    """
    total = 0.0
    times: list[dt.datetime] = []
    over = False
    for entry in entries:
        mg = entry.get("caffeine_mg")
        if not mg:
            continue
        total += mg
        if entry["created_at"].astimezone(zone).date() == day:
            times.append(entry["created_at"])
        over = over or mg > SINGLE_DOSE_MG
    for dose in doses:
        total += dose["mg"]
        times.append(dose["taken_at"])
        over = over or dose["mg"] > SINGLE_DOSE_MG
    return CaffeineDay(total, max(times) if times else None, over)


def dose_errors(mg: float, taken_at: dt.datetime) -> list[str]:
    """Kontrola dawki wpisanej ręcznie. Godzina musi mieć strefę (zasada 10)."""
    errors = []
    if not 0 < mg <= DOSE_MAX_MG:
        errors.append(f"Dawka kofeiny większa od zera, najwyżej {DOSE_MAX_MG:g} mg.")
    if taken_at.tzinfo is None:
        errors.append("Godzina wzięcia musi mieć strefę czasową.")
    return errors


# ---------- źródła kofeiny w kafelku (09.12.2026) ----------


@dataclass(frozen=True)
class BuiltinDrink:
    """Napój z kofeiną zakładany przez serwer, żeby kafelek Kofeina działał od pierwszego dnia.

    Wartości na 100 ml. Stały `client_id` chroni przed duplikatem (jak woda w Płynach).
    """

    client_id: uuid.UUID
    name: str
    amount_ml: float  # typowa porcja: podpowiedź ilości, dopóki nie ma historii
    per_100: Mapping[str, float]
    caffeine_mg: float  # na 100 ml
    source: str  # 'reference' (tabela USDA) albo 'estimated' (typowa etykieta)


def _macros(kcal, protein, fat, sat, carbs, sugars, salt) -> dict[str, float]:
    return {
        "kcal": kcal,
        "protein_g": protein,
        "fat_g": fat,
        "sat_fat_g": sat,
        "carbs_g": carbs,
        "sugars_g": sugars,
        "fiber_g": 0.0,
        "salt_g": salt,
    }


# Kawa, espresso i herbata: USDA SR Legacy (14209, 14210, 14355), parzone na wodzie z kranu.
# Energetyk: typowa etykieta w UE (Monster, Red Bull: 32 mg kofeiny, ok. 46 kcal i 11 g cukru
# na 100 ml), więc `estimated`; własną puszkę najlepiej zeskanować.
BUILTIN_DRINKS: tuple[BuiltinDrink, ...] = (
    BuiltinDrink(
        uuid.UUID("5f0c1a52-6b1e-4f43-9d0e-77a7e1f0d101"),
        "Kawa czarna",
        250,
        _macros(1, 0.12, 0.02, 0.0, 0.0, 0.0, 0.01),
        40,
        "reference",
    ),
    BuiltinDrink(
        uuid.UUID("5f0c1a52-6b1e-4f43-9d0e-77a7e1f0d102"),
        "Espresso",
        30,
        _macros(9, 0.12, 0.18, 0.09, 1.67, 0.0, 0.04),
        212,
        "reference",
    ),
    BuiltinDrink(
        uuid.UUID("5f0c1a52-6b1e-4f43-9d0e-77a7e1f0d103"),
        "Herbata czarna",
        250,
        _macros(1, 0.0, 0.0, 0.0, 0.3, 0.0, 0.01),
        20,
        "reference",
    ),
    BuiltinDrink(
        uuid.UUID("5f0c1a52-6b1e-4f43-9d0e-77a7e1f0d104"),
        "Napój energetyczny",
        500,
        _macros(46, 0.0, 0.0, 0.0, 11.0, 11.0, 0.2),
        32,
        "estimated",
    ),
)
RECENT_SOURCES_LIMIT = 8


def caffeine_sources(
    recent: Iterable[Mapping],
    builtins: Sequence[tuple[int, float]],
    limit: int = RECENT_SOURCES_LIMIT,
) -> list[tuple[int, float]]:
    """Źródła kofeiny do wyboru: (produkt, podpowiedź ilości).

    Najpierw produkty z kofeiną, które ostatnio piłeś albo jadłeś (`recent`: wpisy z kluczami
    `food_id`, `amount` i `caffeine_mg`, od najnowszego), z ilością z ostatniego razu, do
    `limit`; potem wbudowane napoje (`builtins`: produkt i typowa porcja), których jeszcze
    nie ma na liście. Wpis bez kofeiny (brak danych albo 0 mg) nie trafia na listę.
    """
    picks: dict[int, float] = {}
    for entry in recent:
        food_id = entry.get("food_id")
        mg = entry.get("caffeine_mg")
        if food_id is None or not mg or mg <= 0 or food_id in picks:
            continue
        if len(picks) >= limit:
            break
        picks[food_id] = float(entry["amount"])
    for food_id, amount in builtins:
        picks.setdefault(food_id, float(amount))
    return list(picks.items())
