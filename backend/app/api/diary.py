"""Dziennik dnia: wpisy posiłków i sumy."""

import datetime as dt
import logging
import uuid
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, sessionmaker

from app.ai.router import AiRouter
from app.api.deps import current_user_id, get_ai_router, get_fdc_client, require_user
from app.api.diet import Per100 as MacroValues
from app.api.training import load_or_none
from app.api.weight import template as meet_template
from app.config import Settings, get_settings
from app.core.caffeine import (
    DAILY_LIMIT_MG,
    DEFAULT_DOSE_NAME,
    SINGLE_DOSE_MG,
    caffeine_day,
    dose_errors,
    entry_caffeine,
)
from app.core.diary import (
    MEAL_SLOTS,
    RECENT_MEALS_LIMIT,
    day_totals,
    freeze_portion,
    month_days,
    recent_meals,
    scale_portion,
)
from app.core.fluids import (
    GOAL_ML_PER_KG,
    fluids_ml,
)
from app.core.micros import clean_micros
from app.core.nutrients import MACRO_KEYS, macro_errors
from app.core.supplements import supplement_daily
from app.core.text_pl import num
from app.core.week import MIN_MICROS, average, micro_gaps, micro_week
from app.core.week import day_totals as day_totals_range
from app.db import repo
from app.db.models import AiRun, CaffeineDose, MealEntry
from app.db.session import get_db, get_session_factory
from app.fdc.client import FdcClient
from app.services import micros_fill
from app.services.fluid_goal import fluid_goals

router = APIRouter(prefix="/api/diary", tags=["diary"], dependencies=[Depends(require_user)])
log = logging.getLogger(__name__)

MealSlot = Literal["breakfast", "second_breakfast", "lunch", "snack", "dinner", "drinks"]
assert MealSlot.__args__ == MEAL_SLOTS  # jedna lista posiłków w core/diary.py


class EstimateIn(BaseModel):
    """Składnik ze zdjęcia lub opisu, którego nie ma w bazie: szacunek modelu na 100 g."""

    name: str = Field(min_length=1, max_length=120)
    per_100: MacroValues
    # Szacunek mikroskładników na 100 g ({id: ilość}); bez danych: pusty słownik.
    micros_per_100: dict[str, float] = Field(default_factory=dict)


class EntryIn(BaseModel):
    date: dt.date
    meal_slot: MealSlot
    food_id: int | None = None  # None dla składnika z AI (produkt zakłada serwer) i kopii
    estimate: EstimateIn | None = None
    # Kopia wpisu z innego dnia lub posiłku (22.11.2026): wartości przenoszone z tego wpisu.
    copy_of: uuid.UUID | None = None
    amount: float = Field(gt=0, le=5000)  # gramy albo mililitry, zależnie od produktu
    # meal: dodany z zapisanego posiłku (krok 6); photo/text: ze szkicu AI (etap 2);
    # copy: skopiowany z poprzedniego posiłku
    source: Literal["scan", "search", "photo", "text", "manual", "meal", "copy"] = "scan"
    ai_run_id: int | None = None  # wywołanie modelu, z którego pochodzi wpis
    # Danie, do którego należy wpis (30.11.2026). Pole pominięte: bez zmian; jawny null:
    # wpis wychodzi z dania. Zapis z kolejki sprzed tej wersji nie rozbija dań.
    dish_id: uuid.UUID | None = None
    dish_name: str | None = Field(default=None, max_length=120)


class EntryOut(BaseModel):
    id: uuid.UUID
    date: dt.date
    meal_slot: MealSlot
    food_id: int | None
    food_name: str
    amount: float
    unit: Literal["g", "ml"]
    values: MacroValues  # wartości dla tej porcji, zamrożone w chwili dodania
    macro_source: str | None  # estimated = szacunek modelu; inaczej źródło produktu
    source: str
    ai_run_id: int | None
    dish_id: uuid.UUID | None = None
    dish_name: str | None = None
    created_at: dt.datetime
    # Kofeina porcji w mg z zamrożonych `micros` (08.12.2026); brak danych: None.
    caffeine_mg: float | None = None


class DoseOut(BaseModel):
    id: uuid.UUID
    date: dt.date
    taken_at: dt.datetime
    mg: float
    name: str


class CaffeineOut(BaseModel):
    """Kofeina dnia (08.12.2026): wpisy z kofeiną i tabletki. Granice z opinii EFSA."""

    total_mg: float
    limit_mg: float  # dziennie
    single_mg: float  # naraz
    last_at: dt.datetime | None
    over_single: bool
    doses: list[DoseOut]


class DayOut(BaseModel):
    date: dt.date
    entries: list[EntryOut]
    totals: dict[str, float]  # z napojami: kalorie napoju liczą się do dnia
    by_slot: dict[str, dict[str, float]]
    fluids_ml: float  # wypite płyny: suma „Napojów” (08.12.2026)
    caffeine: CaffeineOut


def _values(entry: MealEntry) -> dict[str, float | None]:
    return {key: getattr(entry, key) for key in MACRO_KEYS}


def _entry_out(entry: MealEntry) -> EntryOut:
    return EntryOut(
        id=entry.id,
        date=entry.date,
        meal_slot=entry.meal_slot,
        food_id=entry.food_id,
        food_name=entry.food_name,
        amount=entry.amount,
        unit=entry.unit or "g",
        values=MacroValues(**_values(entry)),
        macro_source=entry.macro_source,
        source=entry.source,
        ai_run_id=entry.ai_run_id,
        dish_id=entry.dish_id,
        dish_name=entry.dish_name,
        created_at=entry.created_at,
        caffeine_mg=entry_caffeine(entry.micros),
    )


def _dose_out(dose: CaffeineDose) -> DoseOut:
    return DoseOut(id=dose.id, date=dose.date, taken_at=dose.taken_at, mg=dose.mg, name=dose.name)


def _caffeine_out(
    entries: list[EntryOut], doses: list[CaffeineDose], date: dt.date, zone: ZoneInfo
) -> CaffeineOut:
    day = caffeine_day(
        ({"caffeine_mg": e.caffeine_mg, "created_at": e.created_at} for e in entries),
        ({"mg": d.mg, "taken_at": d.taken_at} for d in doses),
        date,
        zone,
    )
    return CaffeineOut(
        total_mg=day.total_mg,
        limit_mg=DAILY_LIMIT_MG,
        single_mg=SINGLE_DOSE_MG,
        last_at=day.last_at,
        over_single=day.over_single,
        doses=[_dose_out(d) for d in doses],
    )


def _known_run(db: Session, user_id: int, run_id: int | None) -> int | None:
    """Powiązanie z wywołaniem modelu tylko, gdy takie wywołanie istnieje na tym koncie."""
    run = db.get(AiRun, run_id) if run_id is not None else None
    return run.id if run is not None and run.user_id == user_id else None


def _dish(body: EntryIn, entry: MealEntry | None) -> dict:
    """Danie po zapisie: identyfikator i nazwa zawsze razem."""
    if "dish_id" not in body.model_fields_set:
        return {
            "dish_id": entry.dish_id if entry is not None else None,
            "dish_name": entry.dish_name if entry is not None else None,
        }
    name = (body.dish_name or "").strip()
    if (body.dish_id is None) != (not name):
        raise HTTPException(422, "Danie musi mieć i identyfikator, i nazwę.")
    return {"dish_id": body.dish_id, "dish_name": name or None}


def _estimate(body: EntryIn) -> EstimateIn:
    """Szacunek dla wpisu bez produktu. Tylko wpisy ze zdjęcia lub opisu mogą go mieć."""
    if body.estimate is None or body.source not in ("photo", "text"):
        raise HTTPException(
            422, "Wpis bez produktu musi mieć szacunek wartości i pochodzić ze zdjęcia lub opisu."
        )
    errors = macro_errors(body.estimate.per_100.model_dump())
    if errors:
        raise HTTPException(422, " ".join(errors))
    return body.estimate


@router.put("/entries/{entry_id}", response_model=EntryOut)
def put_entry(
    entry_id: uuid.UUID,
    body: EntryIn,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    fdc: FdcClient = Depends(get_fdc_client),
    ai: AiRouter = Depends(get_ai_router),
    sessions: sessionmaker = Depends(get_session_factory),
    user_id: int = Depends(current_user_id),
) -> EntryOut:
    """Dodaje wpis albo zmienia jego ilość, posiłek lub dzień.

    Idempotentne: identyfikator nadaje telefon, więc powtórka z kolejki offline niczego
    nie dubluje. Wartości odżywcze są zamrażane przy dodaniu. Przy zmianie ilości są
    skalowane, a nie pobierane ponownie z produktu.
    """
    entry = db.get(MealEntry, entry_id)
    if entry is not None and entry.user_id != user_id:
        raise HTTPException(404, "Nie ma takiego wpisu.")
    dish = _dish(body, entry)
    food_id = body.food_id
    if entry is not None and (body.food_id is None or entry.food_id == body.food_id):
        # Zmiana ilości lub posiłku: zamrożone wartości są skalowane (także szacunek modelu).
        # Telefon może nie znać produktu, który serwer założył dla szacunku (food_id None).
        values, micros = scale_portion(_values(entry), entry.micros, body.amount / entry.amount)
        food_name, unit, macro_source = entry.food_name, entry.unit, entry.macro_source
        food_id = entry.food_id
    elif body.food_id is None and body.copy_of is not None:
        # Kopia wpisu: te same zamrożone wartości (przeskalowane do ilości), ten sam produkt.
        original = db.get(MealEntry, body.copy_of)
        if original is None or original.user_id != user_id:
            raise HTTPException(404, "Kopiowany wpis już nie istnieje.")
        values, micros = scale_portion(
            _values(original), original.micros, body.amount / original.amount
        )
        food_name, unit, macro_source = original.food_name, original.unit, original.macro_source
        food_id = original.food_id
    elif body.food_id is None:
        # Szacunek modelu: wartości oznaczone jako `estimated`. Od 22.11.2026 serwer zakłada
        # z niego produkt, żeby dało się go zapisać w posiłku, wyszukać i dodać ponownie.
        estimate = _estimate(body)
        micros_per_100 = {
            nutrient_id: (amount, "estimated")
            for nutrient_id, amount in clean_micros(estimate.micros_per_100).items()
        }
        per_100 = estimate.per_100.model_dump()
        values, micros = freeze_portion(per_100, micros_per_100, body.amount)
        food_name, unit, macro_source = estimate.name.strip(), "g", "estimated"
        food_id = repo.food_from_estimate(db, user_id, food_name, per_100, micros_per_100).id
    else:
        food = repo.visible_food(db, user_id, body.food_id)
        if food is None:
            raise HTTPException(404, "Nie ma takiego produktu.")
        per_100 = {key: getattr(food, key) for key in MACRO_KEYS}
        micros_per_100 = {
            m.nutrient_id: (m.amount_per_100g, m.source) for m in repo.food_micros(db, food.id)
        }
        values, micros = freeze_portion(per_100, micros_per_100, body.amount)
        food_name, unit, macro_source = food.name, food.unit or "g", food.macro_source

    entry = repo.save_meal_entry(
        db,
        user_id,
        entry,
        entry_id,
        date=body.date,
        meal_slot=body.meal_slot,
        food_id=food_id,
        food_name=food_name,
        amount=body.amount,
        unit=unit,
        micros=micros,
        macro_source=macro_source,
        source=body.source,
        ai_run_id=entry.ai_run_id if entry is not None else _known_run(db, user_id, body.ai_run_id),
        **dish,
        **values,
    )
    if settings.micros_autofill and entry.food_id is not None and not entry.micros:
        # Witaminy z tabeli USDA w tle: odpowiedź nie czeka na USDA ani na model.
        background.add_task(_autofill_in_background, sessions, user_id, entry.food_id, fdc, ai)
    return _entry_out(entry)


async def _autofill_in_background(
    sessions: sessionmaker, user_id: int, food_id: int, fdc: FdcClient, ai: AiRouter
) -> None:
    """Uzupełnianie po odpowiedzi. Błąd nie może zepsuć dziennika: tylko trafia do logu."""
    try:
        with sessions() as db:
            food = await run_in_threadpool(repo.visible_food, db, user_id, food_id)
            if food is not None:
                await micros_fill.auto_fill(db, user_id, food, fdc, ai)
    except Exception:  # noqa: BLE001 - zadanie w tle: zapis wpisu już się udał
        log.exception("Uzupełnianie witamin w tle nieudane (produkt %s)", food_id)


@router.delete("/entries/{entry_id}", status_code=204)
def delete_entry(
    entry_id: uuid.UUID, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> Response:
    """Idempotentne: usunięcie wpisu, którego już nie ma, też kończy się powodzeniem."""
    if not repo.delete_meal_entry(db, user_id, entry_id):
        raise HTTPException(404, "Nie ma takiego wpisu.")
    return Response(status_code=204)


# ---------- poprzednie posiłki (22.11.2026) ----------

RECENT_DAYS = 14


class RecentMealOut(BaseModel):
    date: dt.date
    meal_slot: MealSlot
    kcal: float
    entries: list[EntryOut]


@router.get("/recent-meals/{day}", response_model=list[RecentMealOut])
def get_recent_meals(
    day: dt.date, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> list[RecentMealOut]:
    """Posiłki z ostatnich dwóch tygodni do `day` włącznie, do skopiowania jednym stuknięciem."""
    entries = repo.meal_entries_between(db, user_id, day - dt.timedelta(days=RECENT_DAYS - 1), day)
    rows = [{"date": e.date, "meal_slot": e.meal_slot, **_values(e)} for e in entries]
    meals = []
    # Jeden więcej: telefon pomija posiłek, do którego właśnie dodaje.
    for date, slot, indices in recent_meals(rows, limit=RECENT_MEALS_LIMIT + 1):
        group = [entries[i] for i in indices]
        meals.append(
            RecentMealOut(
                date=date,
                meal_slot=slot,
                kcal=day_totals(rows[i] for i in indices)["totals"]["kcal"],
                entries=[_entry_out(e) for e in group],
            )
        )
    return meals


class MonthDayOut(BaseModel):
    date: dt.date
    entries: int
    kcal: float


@router.get("/month/{month}", response_model=list[MonthDayOut])
def get_month(
    month: str, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> list[MonthDayOut]:
    """Dni miesiąca („RRRR-MM") z wpisami: kropki w kalendarzu kopiowania posiłku."""
    try:
        days = month_days(month)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    entries = repo.meal_entries_between(db, user_id, days[0], days[-1])
    totals = day_totals_range(days, ({"date": e.date, **_values(e)} for e in entries))
    return [
        MonthDayOut(date=d.date, entries=d.entries, kcal=d.totals["kcal"])
        for d in totals
        if d.entries > 0
    ]


# ---------- tydzień (etap 6) ----------


class DayTotalOut(BaseModel):
    date: dt.date
    entries: int
    totals: dict[str, float]


class MicroWeekOut(BaseModel):
    nutrient_id: str
    name_pl: str
    unit: str
    group: str  # vitamin | mineral
    rda: float | None
    avg_amount: float  # z jedzenia i suplementów
    supplement_amount: float  # w tym z suplementów (24.11.2026)
    percent_rda: float | None
    share_trusted: float
    share_estimated: float
    share_missing: float


class WeekOut(BaseModel):
    start: dt.date
    end: dt.date
    days: list[DayTotalOut]
    logged_days: int
    average: dict[str, float] | None  # średnia z dni z wpisami
    micros: list[MicroWeekOut]


WEEK_DAYS = 7


class GapOut(BaseModel):
    food_id: int
    name: str
    brand: str | None
    kcal: float
    share: float  # udział w kaloriach tygodnia
    entries: int
    # Produkt ma już mikroskładniki (np. dopasowany do tabeli): wystarczy uzupełnić wpisy.
    has_micros: bool
    checked: bool  # automat już szukał produktu w tabeli (bez pewnego wyniku: wybór ręczny)


class GapsOut(BaseModel):
    foods: list[GapOut]
    share_without_food: float  # wpisy bez produktu (szacunki AI sprzed 18.11.2026)


@router.get("/week/{end}/gaps", response_model=GapsOut)
def get_week_gaps(
    end: dt.date, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> GapsOut:
    """Produkty z tygodnia bez danych o witaminach: lista do uzupełnienia z tabeli USDA."""
    start = end - dt.timedelta(days=WEEK_DAYS - 1)
    entries = repo.meal_entries_between(db, user_id, start, end)
    gaps, orphan = micro_gaps(
        {"food_id": e.food_id, "kcal": e.kcal, "micros": e.micros} for e in entries
    )
    foods = {f.id: f for f in repo.foods_by_ids(db, user_id, [g.food_id for g in gaps])}
    return GapsOut(
        foods=[
            GapOut(
                food_id=g.food_id,
                name=foods[g.food_id].name,
                brand=foods[g.food_id].brand,
                kcal=g.kcal,
                share=g.share,
                entries=g.entries,
                has_micros=len(repo.food_micros(db, g.food_id)) >= MIN_MICROS,
                checked=foods[g.food_id].fdc_checked_at is not None,
            )
            for g in gaps
            if g.food_id in foods
        ],
        share_without_food=orphan,
    )


class AutofillOut(BaseModel):
    filled: list[str]  # dopasowane teraz do tabeli
    completed: list[str]  # produkty z danymi: uzupełniono tylko wpisy
    no_match: list[str]  # bez pewnego dopasowania: wybór ręczny w karcie produktu
    postponed: list[str]  # sieć albo limit: kolejna próba przy następnym otwarciu


@router.post("/week/{end}/autofill", response_model=AutofillOut)
async def autofill_week(
    end: dt.date,
    db: Session = Depends(get_db),
    fdc: FdcClient = Depends(get_fdc_client),
    ai: AiRouter = Depends(get_ai_router),
    user_id: int = Depends(current_user_id),
) -> AutofillOut:
    """Uzupełnia witaminy produktów z tygodnia bez danych (decyzja właściciela z 18.11.2026).

    Idempotentne: produkt sprawdzony bez wyniku nie jest wyszukiwany ponownie.
    """
    start = end - dt.timedelta(days=WEEK_DAYS - 1)
    entries = await run_in_threadpool(repo.meal_entries_between, db, user_id, start, end)
    gaps, _ = micro_gaps(
        {"food_id": e.food_id, "kcal": e.kcal, "micros": e.micros} for e in entries
    )
    out = AutofillOut(filled=[], completed=[], no_match=[], postponed=[])
    buckets = {
        micros_fill.Outcome.FILLED: out.filled,
        micros_fill.Outcome.ALREADY: out.completed,
        micros_fill.Outcome.NO_MATCH: out.no_match,
        micros_fill.Outcome.ERROR: out.postponed,
    }
    for gap in gaps:
        food = await run_in_threadpool(repo.visible_food, db, user_id, gap.food_id)
        if food is None:
            continue
        name = food.name
        try:
            outcome = await micros_fill.auto_fill(db, user_id, food, fdc, ai)
        except Exception:  # noqa: BLE001 - np. równoległe uzupełnianie w tle tego samego produktu
            log.exception("Uzupełnianie witamin nieudane (produkt %s)", gap.food_id)
            await run_in_threadpool(db.rollback)
            outcome = micros_fill.Outcome.ERROR  # spróbujemy przy następnym otwarciu
        buckets[outcome].append(name)
    return out


@router.get("/week/{end}", response_model=WeekOut)
def get_week(
    end: dt.date, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> WeekOut:
    """Ostatnie 7 dni do `end` włącznie: sumy dni, średnia i pokrycie norm mikroskładników."""
    start = end - dt.timedelta(days=WEEK_DAYS - 1)
    entries = repo.meal_entries_between(db, user_id, start, end)
    days = day_totals_range(
        [start + dt.timedelta(days=i) for i in range(WEEK_DAYS)],
        ({"date": e.date, **_values(e)} for e in entries),
    )
    logged = sum(1 for d in days if d.entries > 0)
    dictionary = {n.id: n for n in repo.micro_nutrients(db)}
    # Suplementy odhaczone w tych 7 dniach: średnio na dzień, doliczane do jedzenia.
    from_supplements = supplement_daily(
        repo.supplement_intakes_between(db, user_id, start, end),
        repo.supplement_doses(db, user_id),
        WEEK_DAYS,
    )
    coverage = micro_week(
        ({"kcal": e.kcal, "micros": e.micros} for e in entries),
        {nid: n.rda for nid, n in dictionary.items()},
        logged,
        from_supplements,
    )
    return WeekOut(
        start=start,
        end=end,
        days=[DayTotalOut(**vars(d)) for d in days],
        logged_days=logged,
        average=average(days),
        micros=[
            MicroWeekOut(
                **vars(c),
                name_pl=dictionary[c.nutrient_id].name_pl,
                unit=dictionary[c.nutrient_id].unit,
                group=dictionary[c.nutrient_id].grp,
                rda=dictionary[c.nutrient_id].rda,
            )
            for c in coverage
        ],
    )


# ---------- kofeina poza dziennikiem: tabletki (08.12.2026) ----------


class DoseIn(BaseModel):
    date: dt.date  # dzień według zegara telefonu
    taken_at: dt.datetime  # z przesunięciem strefy, np. 2026-12-08T17:30:00+01:00
    mg: float
    name: str = Field(default=DEFAULT_DOSE_NAME, min_length=1, max_length=60)


@router.put("/caffeine/{dose_id}", response_model=DoseOut)
def put_dose(
    dose_id: uuid.UUID,
    body: DoseIn,
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> DoseOut:
    """Dodaje albo zmienia dawkę kofeiny. Idempotentne (UUID z telefonu)."""
    errors = dose_errors(body.mg, body.taken_at)
    if errors:
        raise HTTPException(422, " ".join(errors))
    name = body.name.strip() or DEFAULT_DOSE_NAME
    dose = repo.save_caffeine_dose(db, user_id, dose_id, body.date, body.taken_at, body.mg, name)
    if dose is None:
        raise HTTPException(404, "Nie ma takiej dawki.")
    return _dose_out(dose)


@router.delete("/caffeine/{dose_id}", status_code=204)
def delete_dose(
    dose_id: uuid.UUID, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> Response:
    """Idempotentne: usunięcie dawki, której już nie ma, też kończy się powodzeniem."""
    if not repo.delete_caffeine_dose(db, user_id, dose_id):
        raise HTTPException(404, "Nie ma takiej dawki.")
    return Response(status_code=204)


# ---------- cel płynów (08.12.2026) ----------


class FluidGoalOut(BaseModel):
    goal_ml: float | None  # brak: tydzień startowy albo brak masy ciała
    body_kg: float | None
    note: str  # skąd cel albo dlaczego go nie ma
    training_ml: float = 0  # dodatek na trening tego dnia (0: dzień bez treningu)


@router.get("/fluid-goal/{day}", response_model=FluidGoalOut)
def get_fluid_goal(
    day: dt.date,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user_id: int = Depends(current_user_id),
) -> FluidGoalOut:
    """Cel płynów na dzień: 35 ml na kg trendu masy ciała, w dzień treningowy więcej
    (500 ml na godzinę sesji), poza tygodniem startowym.

    Osobno od dziennika, bo masa ciała i treningi dnia wymagają wczytania planu.
    """
    data = load_or_none(db, user_id)
    goal = fluid_goals(db, user_id, data, day, day, ZoneInfo(settings.default_timezone))[day]
    if goal.meet_days_before is not None:
        texts = {d.days_before: d.texts for d in meet_template(db, user_id)}
        planned = texts.get(goal.meet_days_before, {}).get("fluids")
        note = (
            f"Tydzień startowy: płyny według Twojego szablonu: {planned}."
            if planned
            else "Tydzień startowy: cel płynów wpisujesz w szablonie tygodnia startowego."
        )
        return FluidGoalOut(goal_ml=None, body_kg=None, note=note)
    if goal.body_kg is None:
        return FluidGoalOut(
            goal_ml=None,
            body_kg=None,
            note="Cel płynów liczy się z masy ciała: zważ się albo uzupełnij Profil.",
        )
    base = f"{num(GOAL_ML_PER_KG)} ml na kg masy ciała ({num(goal.body_kg, 1)} kg, {goal.source})"
    if goal.sessions:
        what = ", ".join(
            f"{s.day['code']} ({s.day['minutes']}\u00a0min)"
            if s.day.get("minutes")
            else s.day["code"]
            for s in goal.sessions
        )
        note = f"Dzień treningowy: {base} + {num(goal.training_ml)} ml na trening {what}."
    elif data:
        note = f"Dzień bez treningu: {base}."
    else:
        note = f"Cel: {base}."
    return FluidGoalOut(
        goal_ml=goal.goal_ml, body_kg=goal.body_kg, note=note, training_ml=goal.training_ml
    )


@router.get("/{day}", response_model=DayOut)
def get_day(
    day: dt.date,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user_id: int = Depends(current_user_id),
) -> DayOut:
    entries = repo.meal_entries_for_day(db, user_id, day)
    sums = day_totals({"meal_slot": e.meal_slot, **_values(e)} for e in entries)
    order = {slot: i for i, slot in enumerate(MEAL_SLOTS)}
    entries.sort(key=lambda e: order.get(e.meal_slot, len(order)))  # stabilne: w posiłku wg czasu
    out = [_entry_out(e) for e in entries]
    return DayOut(
        date=day,
        entries=out,
        fluids_ml=fluids_ml({"meal_slot": e.meal_slot, "amount": e.amount} for e in entries),
        caffeine=_caffeine_out(
            out,
            repo.caffeine_doses_for_day(db, user_id, day),
            day,
            ZoneInfo(settings.default_timezone),
        ),
        **sums,
    )
