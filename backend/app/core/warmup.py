"""Rozgrzewka przed bojem w zwykłym treningu (09.12.2026).

Drabinka od pustego gryfu do 85% ciężaru roboczego, z talerzami na stronę. Tylko przed
pierwszym ćwiczeniem danego boju w sesji: kolejne (np. seria po singlu) są już po rozgrzewce.
Rozgrzewka pod test i zawody (pod otwarcie) to osobna drabinka w `core/meet.py`.
"""

from dataclasses import dataclass

from app.core.season import BAR_KG, COLLARS_KG, plates_for
from app.core.training import round_to_step

# Drabinka z zasad planu (decyzja właściciela 11.12.2026, ta sama dla serii i singli):
# „sztanga × 8–10, 40% × 5, 55% × 3, 65% × 2, 75% × 1, 85% × 1”.
# (ułamek ciężaru roboczego, powtórzenia).
LADDER = ((0.4, 5), (0.55, 3), (0.65, 2), (0.75, 1), (0.85, 1))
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
