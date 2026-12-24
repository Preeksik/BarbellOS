"""Automatyczne uzupełnianie witamin i minerałów z tabel USDA (etap 6).

Decyzja właściciela z 18.11.2026: produkt dopasowuje się do tabeli sam, bez zatwierdzania.
Ręcznie zostają tylko produkty bez pewnego dopasowania, a każde dopasowanie można zmienić
w karcie produktu. Dopasowany produkt od razu uzupełnia brakujące mikroskładniki swoich
wpisów (kalorie i makro wpisów pozostają zamrożone).

To nie jest `core/`: moduł woła sieć (USDA, model AI) i bazę. Decyzje liczbowe (ocena
dopasowania, wiarygodność kalorii, łączenie źródeł) są w `core/micros.py`.
"""

import logging
from datetime import UTC, datetime
from enum import StrEnum

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.ai.prompts import FOOD_QUERY_PROMPT
from app.ai.router import AiRouter, AllProvidersFailed, Task
from app.ai.schemas import FoodQuery
from app.core.micros import (
    MIN_MICROS,
    auto_match,
    clean_micros,
    fill_missing_micros,
    merge_micros,
    table_source,
)
from app.db import repo
from app.db.models import Food
from app.fdc.client import FdcClient, FdcError, FdcFood
from app.services.ai_calls import AiLimitExceeded, release, run_logged

log = logging.getLogger(__name__)


class QueryUnavailable(Exception):
    """Nie udało się przetłumaczyć nazwy produktu (model nie odpowiedział albo limit konta)."""


class Outcome(StrEnum):
    FILLED = "filled"  # dopasowany do tabeli i uzupełniony
    ALREADY = "already"  # produkt miał dane; uzupełniono tylko wpisy
    NO_MATCH = "no_match"  # brak pewnego dopasowania: zostaje do ręcznego wyboru
    ERROR = "error"  # sieć albo limit: spróbujemy następnym razem


async def query_for(db: Session, user_id: int, food: Food, ai: AiRouter) -> str:
    """Zapytanie po angielsku: zapamiętana nazwa angielska albo tłumaczenie przez AI.

    Model jest wołany bez trzymania wątku, zapis nazwy idzie przez pulę wątków.
    """
    if food.name_en:
        return food.name_en
    await run_in_threadpool(release, db)  # połączenie wraca do puli na czas czekania
    try:
        result, _ = await run_logged(
            db, user_id, ai, Task.FOOD_QUERY, FOOD_QUERY_PROMPT.format(name=food.name), FoodQuery
        )
    except (AllProvidersFailed, AiLimitExceeded) as exc:
        raise QueryUnavailable(str(exc)) from exc
    query = " ".join(result.data.query_en.split())[:120]
    if query:
        food.name_en = query  # następnym razem bez wywołania modelu
        await run_in_threadpool(db.commit)
    return query or food.name


def kept_micros(db: Session, food: Food) -> dict[str, tuple[float, str]]:
    """Mikroskładniki z etykiety lub wpisane ręcznie: tabela ich nie zastępuje."""
    return {
        m.nutrient_id: (m.amount_per_100g, m.source)
        for m in repo.food_micros(db, food.id)
        if m.source in ("label", "user")
    }


def apply_record(db: Session, food: Food, record: FdcFood) -> None:
    """Mikroskładniki produktu z rekordu USDA (etykieta ma pierwszeństwo)."""
    micros = merge_micros(
        kept_micros(db, food), clean_micros(record.micros), table_source(bool(food.barcode))
    )
    repo.set_food_micros(db, food, micros, record.fdc_id, record.description[:255])
    food.fdc_checked_at = datetime.now(UTC)
    db.commit()


def backfill_entries(db: Session, food: Food, user_id: int) -> int:
    """Uzupełnia brakujące mikroskładniki wpisów konta z tym produktem.

    Produkt bywa wspólny, ale dziennik innego konta nigdy się od tego nie zmienia.
    Zwraca liczbę zmienionych wpisów.
    """
    per_100 = {m.nutrient_id: (m.amount_per_100g, m.source) for m in repo.food_micros(db, food.id)}
    updated = 0
    for entry in repo.entries_of_food(db, food.id, user_id):
        filled = fill_missing_micros(entry.micros, per_100, entry.amount)
        if filled is not None:
            entry.micros = filled
            updated += 1
    db.commit()
    return updated


def _settled(db: Session, user_id: int, food: Food) -> Outcome | None:
    """Wynik bez sieci, gdy produkt ma dane albo był już sprawdzany; inaczej None."""
    if len(repo.food_micros(db, food.id)) >= MIN_MICROS:
        backfill_entries(db, food, user_id)
        return Outcome.ALREADY
    if food.fdc_checked_at is not None:
        return Outcome.NO_MATCH  # już sprawdzany bez wyniku albo dopasowanie usunięte ręcznie
    return None


async def auto_fill(db: Session, user_id: int, food: Food, fdc: FdcClient, ai: AiRouter) -> Outcome:
    """Dopasowuje produkt do tabeli USDA bez pytania i uzupełnia jego wpisy
    na koncie `user_id`. Temu kontu liczy się też tłumaczenie nazwy przez model.

    Baza i synchroniczny klient USDA idą przez pulę wątków, model jest wołany bez niej.
    """
    settled = await run_in_threadpool(_settled, db, user_id, food)
    if settled is not None:
        return settled
    try:
        query = await query_for(db, user_id, food, ai)
        candidates = await run_in_threadpool(fdc.search, query)
    except (QueryUnavailable, FdcError) as exc:
        log.info("Uzupełnianie witamin dla %s odłożone: %s", food.id, exc)
        return Outcome.ERROR
    return await run_in_threadpool(_apply_match, db, user_id, food, query, candidates)


def _apply_match(
    db: Session, user_id: int, food: Food, query: str, candidates: list[FdcFood]
) -> Outcome:
    chosen = auto_match(query, food.kcal, [(c.fdc_id, c.description, c.kcal) for c in candidates])
    if chosen is None:
        food.fdc_checked_at = datetime.now(UTC)
        db.commit()
        return Outcome.NO_MATCH
    record = next(c for c in candidates if c.fdc_id == chosen)
    apply_record(db, food, record)
    backfill_entries(db, food, user_id)
    return Outcome.FILLED
