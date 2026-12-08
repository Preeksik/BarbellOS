"""Kofeina dnia (08.12.2026): z napojów i jedzenia oraz z tabletek.

Kofeina produktu jest składnikiem w słowniku (`caffeine`, mg na 100 g lub 100 ml), więc wpis
dziennika zamraża ją w `micros` jak witaminy. Tabletki to osobne dawki z godziną wzięcia.
Granice są informacją z opinii EFSA, a nie zaleceniem dawki.
"""

import datetime as dt
from collections.abc import Iterable, Mapping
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
