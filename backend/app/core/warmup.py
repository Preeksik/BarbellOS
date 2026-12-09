"""Rozgrzewka przed bojem w zwykłym treningu (09.12.2026).

Drabinka od pustego gryfu do ok. 92% ciężaru roboczego, z talerzami na stronę. Tylko przed
pierwszym ćwiczeniem danego boju w sesji: kolejne (np. seria po singlu) są już po rozgrzewce.
Rozgrzewka pod test i zawody (pod otwarcie) to osobna drabinka w `core/meet.py`.
"""

from dataclasses import dataclass

from app.core.season import BAR_KG, COLLARS_KG, plates_for
from app.core.training import round_to_step

# [ZAŁOŻENIE] Typowa drabinka: (ułamek ciężaru roboczego, powtórzenia). Coraz mniej powtórzeń,
# żeby rozgrzać, a nie zmęczyć przed seriami roboczymi.
LADDER = ((0.5, 5), (0.7, 3), (0.85, 2), (0.92, 1))
BAR_REPS = {"S": 8, "B": 8, "D": 5}


@dataclass(frozen=True)
class WarmupStep:
    kg: float
    reps: int
    plates: list[float]  # na stronę, od największego; pusty = pusta sztanga


def warmup_for(
    work_kg: float, lift: str, collars: bool = False, largest: float = 25
) -> list[WarmupStep]:
    """Drabinka rozgrzewkowa pod ciężar roboczy `work_kg`: każdy krok cięższy od
    poprzedniego i lżejszy od roboczego. Ciężar roboczy na pustym gryfie: brak rozgrzewki.

    Z zaciskami (2 × 2,5 kg) najlżejszy ciężar z talerzami to gryf z zaciskami, więc kroki
    pomiędzy podnosimy do niego.
    """
    if work_kg <= BAR_KG:
        return []
    with_collars = BAR_KG + (COLLARS_KG if collars else 0)
    steps = [WarmupStep(float(BAR_KG), BAR_REPS.get(lift, 8), [])]
    for share, reps in LADDER:
        kg = float(round_to_step(work_kg * share))
        if BAR_KG < kg < with_collars:
            kg = float(with_collars)
        if kg <= steps[-1].kg or kg >= work_kg:
            continue
        steps.append(WarmupStep(kg, reps, plates_for(kg, collars, largest) or []))
    return steps
