"""Suplementacja (23.11.2026): lista suplementów i odhaczanie, co wzięte danego dnia.

Suplement to pozycja z listy, a nie produkt w dzienniku: nie ma kalorii, a liczy się to,
czy wzięty był codziennie. Tu jest tylko logika dni; zapis jest w `api/supplements.py`.
"""

import re
from collections.abc import Hashable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta

from app.core.search import words
from app.core.text_pl import num

HISTORY_DAYS = 7  # kropki „ostatni tydzień" przy suplemencie
MAX_NAME = 80
MAX_DOSE = 40


def streak(taken: Iterable[date], day: date) -> int:
    """Ile dni z rzędu suplement był wzięty, licząc do `day`.

    Gdy w `day` jeszcze nie wzięty, seria liczy się od dnia wcześniej: rano przed
    odhaczeniem nie pokazujemy zera, tylko serię do wczoraj.
    """
    days = set(taken)
    current = day if day in days else day - timedelta(days=1)
    count = 0
    while current in days:
        count += 1
        current -= timedelta(days=1)
    return count


def last_days(taken: Iterable[date], day: date, n: int = HISTORY_DAYS) -> list[bool]:
    """Czy wzięty w każdym z `n` dni kończących się na `day` (od najstarszego)."""
    days = set(taken)
    return [day - timedelta(days=offset) in days for offset in range(n - 1, -1, -1)]


def as_yesterday[T: Hashable](
    today: Iterable[T], yesterday: Iterable[T], active: Iterable[T]
) -> list[T]:
    """Stan dnia po „To co wczoraj": dzisiejsze plus wczorajsze, tylko z bieżącej listy.

    Niczego nie odznacza: jeśli dziś wzięte jest coś, czego wczoraj nie było, zostaje.
    Kolejność według listy suplementów.
    """
    chosen = set(today) | set(yesterday)
    return [supplement_id for supplement_id in active if supplement_id in chosen]


def supplement_errors(name: str, dose: str | None) -> list[str]:
    errors = []
    if not name.strip():
        errors.append("Nazwa suplementu nie może być pusta.")
    elif len(name.strip()) > MAX_NAME:
        errors.append(f"Nazwa suplementu może mieć najwyżej {MAX_NAME} znaków.")
    if dose is not None and len(dose.strip()) > MAX_DOSE:
        errors.append(f"Dawka może mieć najwyżej {MAX_DOSE} znaków.")
    return errors


# ---------- składniki dawki (24.11.2026) ----------

# Jednostki międzynarodowe tylko tam, gdzie przelicznik jest jednoznaczny: witamina D
# (cholekalcyferol i ergokalcyferol): 1 µg = 40 IU. Dla A i E zależy od formy, więc ich
# IU nie przyjmujemy (wpisuje się µg albo mg z opakowania).
IU_PER_UG = {"vit_d": 40.0}
MICRO_UNITS = ("mg", "µg", "IU")


def to_native(nutrient_id: str, amount: float, unit: str, native_unit: str) -> float:
    """Ilość w jednostce słownika składników (`mg` albo `µg`). Niepasująca: ValueError.

    „ug" i „mcg" z opakowań traktujemy jak „µg".
    """
    unit = {"ug": "µg", "mcg": "µg", "μg": "µg"}.get(unit, unit)
    native = {"μg": "µg"}.get(native_unit, native_unit)
    if amount <= 0:
        raise ValueError("Ilość składnika musi być większa od zera.")
    if unit == "IU":
        if nutrient_id not in IU_PER_UG:
            raise ValueError("Jednostki IU przeliczamy tylko dla witaminy D. Wpisz µg albo mg.")
        micrograms = amount / IU_PER_UG[nutrient_id]
        return micrograms if native == "µg" else micrograms / 1000
    if unit == native:
        return amount
    if unit == "mg" and native == "µg":
        return amount * 1000
    if unit == "µg" and native == "mg":
        return amount / 1000
    raise ValueError(f"Nieznana jednostka: {unit}.")


def supplement_daily(
    taken: Iterable[Hashable], doses: Mapping[Hashable, Mapping[str, float]], days: int
) -> dict[str, float]:
    """Średnio na dzień ze wszystkich odhaczeń w okresie (`taken`: suplement na każde odhaczenie).

    Dzielimy przez liczbę dni okresu, a nie dni z zapisanym jedzeniem: suplement brany
    codziennie daje pełną dawkę, nawet gdy jedzenie zapisano tylko w części dni.
    """
    total: dict[str, float] = {}
    for supplement_id in taken:
        for nutrient_id, amount in doses.get(supplement_id, {}).items():
            total[nutrient_id] = total.get(nutrient_id, 0.0) + amount
    return {nutrient_id: amount / days for nutrient_id, amount in total.items()} if days else {}


# ---------- porcja z etykiety i składniki spoza słownika (30.11.2026) ----------

AMOUNT_UNITS = ("g", "ml", "kaps.", "tabl.", "miarki")
EXTRA_UNITS = ("mg", "g", "µg", "IU", "ml", "mld CFU")
MAX_AMOUNT = 10_000.0
MAX_EXTRAS = 30


@dataclass(frozen=True)
class Extra:
    """Składnik, którego nie ma w słowniku witamin i minerałów (kolagen, MSM)."""

    name: str
    amount: float  # na porcję z etykiety
    unit: str


def portion_ratio(serving: float | None, taken: float | None) -> float:
    """Jaką część porcji z etykiety bierzesz (5 g z 20 g to 0,25)."""
    return taken / serving if serving and taken else 1.0


def portion_errors(serving: float | None, taken: float | None, unit: str | None) -> list[str]:
    if serving is None and taken is None:
        return []
    if serving is None or taken is None:
        return ["Podaj i porcję z etykiety, i ile bierzesz."]
    errors = []
    if not (0 < serving <= MAX_AMOUNT and 0 < taken <= MAX_AMOUNT):
        errors.append("Porcja musi być większa od zera, najwyżej 10000.")
    if unit not in AMOUNT_UNITS:
        errors.append("Wybierz jednostkę porcji.")
    return errors


def extra_errors(extras: Iterable[Extra]) -> list[str]:
    errors = []
    items = list(extras)
    if len(items) > MAX_EXTRAS:
        errors.append(f"Najwyżej {MAX_EXTRAS} składników.")
    for e in items:
        if not 0 < len(e.name.strip()) <= MAX_NAME:
            errors.append("Każdy składnik musi mieć nazwę (do 80 znaków).")
        if not 0 < e.amount <= 1_000_000:
            errors.append(f"{e.name}: ilość musi być większa od zera.")
        if e.unit not in EXTRA_UNITS:
            errors.append(f"{e.name}: nieznana jednostka {e.unit}.")
    return errors


def default_dose(taken: float | None, unit: str | None) -> str | None:
    """Opis dawki, gdy użytkownik go nie wpisał: „5 g"."""
    return f"{num(taken, 2)} {unit}" if taken and unit else None


# Nazwy z etykiet. Tylko dokładne dopasowanie całej nazwy: „cytrynian magnezu 1000 mg" to masa
# związku, a nie magnezu, więc nie może trafić do magnezu.
NUTRIENT_ALIASES: dict[str, tuple[str, ...]] = {
    "vit_a": ("witamina a", "vitamin a", "retinol"),
    "vit_d": ("witamina d", "witamina d3", "vitamin d", "vitamin d3", "cholekalcyferol"),
    "vit_e": ("witamina e", "vitamin e"),
    "vit_k": ("witamina k", "witamina k1", "witamina k2", "vitamin k", "vitamin k2"),
    "vit_c": ("witamina c", "vitamin c", "kwas askorbinowy", "kwas l askorbinowy"),
    "vit_b1": ("witamina b1", "tiamina", "tiamina b1", "vitamin b1", "thiamin"),
    "vit_b2": ("witamina b2", "ryboflawina", "ryboflawina b2", "vitamin b2", "riboflavin"),
    "vit_b3": ("witamina b3", "niacyna", "niacyna b3", "vitamin b3", "niacin"),
    "vit_b6": ("witamina b6", "vitamin b6"),
    "folate": ("kwas foliowy", "foliany", "folian", "witamina b9", "folic acid"),
    "vit_b12": ("witamina b12", "vitamin b12"),
    "calcium": ("wapn", "calcium"),
    "iron": ("zelazo", "iron"),
    "magnesium": ("magnez", "magnesium"),
    "zinc": ("cynk", "zinc"),
    "potassium": ("potas", "potassium"),
    "sodium": ("sod", "sodium"),
    "phosphorus": ("fosfor", "phosphorus"),
    "selenium": ("selen", "selenium"),
    "iodine": ("jod", "iodine"),
}
_BY_ALIAS = {alias: nid for nid, aliases in NUTRIENT_ALIASES.items() for alias in aliases}


def match_nutrient(name: str) -> str | None:
    """Składnik słownika dla nazwy z etykiety („Witamina C / Vitamin C"), albo None."""
    plain = re.sub(r"\([^)]*\)", " ", name).split("/")[0]
    return _BY_ALIAS.get(" ".join(words(plain)))


_UNIT_ALIASES = {
    "ug": "µg",
    "mcg": "µg",
    "μg": "µg",
    "j.m.": "IU",
    "jm": "IU",
    "iu": "IU",
    "cfu": "mld CFU",
    "mld": "mld CFU",
    "mld cfu": "mld CFU",
    "mld jtk": "mld CFU",
}


def clean_unit(unit: str) -> str:
    """Jednostka z etykiety w zapisie aplikacji."""
    key = unit.strip().lower()
    return _UNIT_ALIASES.get(key, key)


@dataclass(frozen=True)
class LabelItem:
    nutrient_id: str | None  # None = składnik spoza słownika
    name: str
    amount: float
    unit: str


def label_items(rows: Iterable[tuple[str, float, str]]) -> list[LabelItem]:
    """Wiersze przepisane z etykiety przez model: dopasowanie do słownika robi kod.

    Wiersz bez ilości albo z nieznaną jednostką odpada; drugi wiersz tego samego składnika
    i witamina w jednostce, której nie przeliczamy, zostają jako zwykły składnik.
    """
    out: list[LabelItem] = []
    used: set[str] = set()
    for raw_name, amount, raw_unit in rows:
        name, unit = raw_name.split("/")[0].strip()[:MAX_NAME], clean_unit(raw_unit)
        if not name or not 0 < amount <= 1_000_000 or unit not in EXTRA_UNITS:
            continue
        nutrient_id = match_nutrient(raw_name)
        convertible = unit in ("mg", "µg") or (unit == "IU" and nutrient_id in IU_PER_UG)
        if nutrient_id and unit == "g":
            amount, unit, convertible = amount * 1000, "mg", True
        if nutrient_id in used or not convertible:
            nutrient_id = None
        if nutrient_id:
            used.add(nutrient_id)
        out.append(LabelItem(nutrient_id, name, amount, unit))
    return out[:MAX_EXTRAS]
