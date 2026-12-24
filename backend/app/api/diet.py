"""Dieta: produkt po kodzie kreskowym, poprawianie wartości, zdjęcie etykiety, własny produkt."""

import logging
import time
import uuid
from datetime import UTC, datetime
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.ai.prompts import LABEL_PROMPT
from app.ai.router import AiRouter, AllProvidersFailed, FailureKind, Task
from app.ai.schemas import LabelExtract
from app.api.deps import (
    OffFetcher,
    OffSearcher,
    current_user_id,
    get_ai_router,
    get_fdc_client,
    get_off_fetcher,
    get_off_searcher,
    require_user,
)
from app.core.barcode import is_valid_ean
from app.core.caffeine import CAFFEINE, caffeine_sources, entry_caffeine
from app.core.fluids import recent_drinks
from app.core.label import image_mime, label_draft
from app.core.micros import MICRO_LIMITS, rank_fdc
from app.core.nutrients import MACRO_KEYS, macro_errors, macro_warnings
from app.core.search import Hit, order_hits, rank
from app.core.stores import brand_variants, split_query, store_of
from app.db import repo
from app.db.models import Food
from app.db.session import get_db
from app.fdc.client import FdcClient, FdcError, FdcRateLimited
from app.off.client import parse_search, search_limiter
from app.services import generic_search, micros_fill
from app.services.ai_calls import run_logged

OFF_RESULTS = 20  # tyle wyników z dużej bazy dostaje telefon, po odsianiu
BRAND_FEW = 5  # mniej wyników z marką i nazwą: dopytujemy o samą markę

router = APIRouter(prefix="/api/foods", tags=["diet"], dependencies=[Depends(require_user)])
log = logging.getLogger(__name__)

# Telefon zmniejsza zdjęcie przed wysłaniem; limit chroni serwer przed resztą.
MAX_LABEL_IMAGE_BYTES = 8 * 1024 * 1024

# Co widzi użytkownik, gdy żaden model nie odpowiedział: (status HTTP, komunikat).
AI_FAILURES: dict[FailureKind, tuple[int, str]] = {
    FailureKind.NOT_CONFIGURED: (
        503,
        "Odczyt etykiety jest wyłączony: na serwerze nie ma klucza GEMINI_API_KEY.",
    ),
    FailureKind.RATE_LIMITED: (
        429,
        "Darmowy limit modelu jest wyczerpany. Spróbuj później albo wpisz wartości ręcznie.",
    ),
    FailureKind.INVALID: (
        502,
        "Model nie odczytał etykiety. Zrób wyraźniejsze zdjęcie albo wpisz wartości ręcznie.",
    ),
    FailureKind.ERROR: (
        502,
        "Model AI nie odpowiada. Spróbuj ponownie albo wpisz wartości ręcznie.",
    ),
}


class MicroOut(BaseModel):
    nutrient_id: str
    amount_per_100g: float
    source: str


class Per100(BaseModel):
    """Osiem wartości z etykiety na 100 g lub 100 ml. Puste pole to brak danych, nie zero."""

    kcal: float | None = None
    protein_g: float | None = None
    fat_g: float | None = None
    sat_fat_g: float | None = None
    carbs_g: float | None = None
    sugars_g: float | None = None
    fiber_g: float | None = None
    salt_g: float | None = None


class FoodOut(BaseModel):
    id: int
    barcode: str | None
    name: str
    brand: str | None
    serving_g: float | None
    unit: Literal["g", "ml"]
    origin: str
    macro_source: str
    source_updated_at: datetime | None
    verified_at: datetime | None
    per_100: Per100
    micros: list[MicroOut]
    warnings: list[str]
    cached: bool
    favorite: bool
    fdc_id: int | None  # rekord tabeli USDA, z którego są mikroskładniki
    fdc_description: str | None


class FoodUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    brand: str | None = Field(default=None, max_length=255)
    serving_g: float | None = Field(default=None, gt=0, le=5000)
    unit: Literal["g", "ml"] = "g"
    per_100: Per100
    # Kofeina w mg na 100 g lub 100 ml, z etykiety (08.12.2026). Pole pominięte: bez zmian
    # (zapisy z kolejki sprzed tej wersji); jawny null: usuwa kofeinę produktu.
    caffeine_mg: float | None = Field(default=None, ge=0, le=MICRO_LIMITS[CAFFEINE])

    @field_validator("name", "brand")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class FoodCreate(FoodUpdate):
    """Własny produkt dla kodu, którego nie ma w źródłach."""

    # Skąd wziął się szkic: wpisany ręcznie albo odczytany ze zdjęcia etykiety.
    origin: Literal["user", "ai_label"] = "user"


class LabelDraftOut(BaseModel):
    """Szkic z etykiety do formularza produktu. Niczego nie zapisuje."""

    name: str | None
    brand: str | None
    serving_g: float | None
    unit: Literal["g", "ml"] | None
    per_100: Per100
    warnings: list[str]


def _food_out(
    db: Session, user_id: int, food: Food, cached: bool, favorites: set[int] | None = None
) -> FoodOut:
    """Produkt z gwiazdką konta. `favorites`: ulubione z całej listy (`foods_out`)."""
    if favorites is None:
        favorites = repo.favorite_ids(db, user_id, [food.id])
    macros = {key: getattr(food, key) for key in MACRO_KEYS}
    return FoodOut(
        id=food.id,
        barcode=food.barcode,
        name=food.name,
        brand=food.brand,
        serving_g=food.serving_g,
        unit=food.unit or "g",
        origin=food.origin,
        macro_source=food.macro_source,
        source_updated_at=food.source_updated_at,
        verified_at=food.verified_at,
        per_100=Per100(**macros),
        micros=[
            MicroOut(nutrient_id=m.nutrient_id, amount_per_100g=m.amount_per_100g, source=m.source)
            for m in repo.food_micros(db, food.id)
        ],
        warnings=macro_warnings(macros),
        cached=cached,
        favorite=food.id in favorites,
        fdc_id=food.fdc_id,
        fdc_description=food.fdc_description,
    )


def foods_out(db: Session, user_id: int, foods: list[Food]) -> list[FoodOut]:
    """Lista produktów z bazy: gwiazdki konta jednym zapytaniem."""
    favorites = repo.favorite_ids(db, user_id, [food.id for food in foods])
    return [_food_out(db, user_id, food, True, favorites) for food in foods]


def _get_food(db: Session, user_id: int, food_id: int) -> Food:
    """Produkt widoczny dla konta. Cudzy prywatny daje ten sam 404 co nieistniejący."""
    food = repo.visible_food(db, user_id, food_id)
    if food is None:
        raise HTTPException(404, "Nie ma takiego produktu.")
    return food


@router.get("/barcode/{barcode}", response_model=FoodOut)
def by_barcode(
    barcode: str,
    db: Session = Depends(get_db),
    fetch: OffFetcher = Depends(get_off_fetcher),
    user_id: int = Depends(current_user_id),
) -> FoodOut:
    if not is_valid_ean(barcode):
        raise HTTPException(422, "Nieprawidłowy kod kreskowy.")
    if food := repo.find_food_by_barcode(db, barcode):
        return _food_out(db, user_id, food, cached=True)
    try:
        draft = fetch(barcode)
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Open Food Facts nie odpowiada. Spróbuj ponownie.") from exc
    if draft is None:
        raise HTTPException(404, "Produktu nie ma w Open Food Facts.")
    draft.barcode = barcode
    return _food_out(db, user_id, repo.save_food_draft(db, draft), cached=False)


def _apply_caffeine(db: Session, user_id: int, food: Food, body: FoodUpdate) -> None:
    """Kofeina z formularza jako składnik produktu ze źródłem `label` (08.12.2026).

    Wpisy konta bez kofeiny dostają ją od razu (`backfill_entries` uzupełnia tylko braki,
    nie zmienia zamrożonych wartości), więc dzisiejszy napój liczy się po poprawce produktu.
    """
    if "caffeine_mg" not in body.model_fields_set:
        return
    micros = {m.nutrient_id: (m.amount_per_100g, m.source) for m in repo.food_micros(db, food.id)}
    if body.caffeine_mg is None:
        micros.pop(CAFFEINE, None)
    else:
        micros[CAFFEINE] = (body.caffeine_mg, "label")
    repo.set_food_micros(db, food, micros, food.fdc_id, food.fdc_description)
    micros_fill.backfill_entries(db, food, user_id)


def _checked_macros(body: FoodUpdate) -> dict[str, float | None]:
    """Wartości z formularza po kontroli. Niemożliwe wartości kończą żądanie błędem 422."""
    if body.name is None:
        raise HTTPException(422, "Nazwa nie może być pusta.")
    macros = body.per_100.model_dump()
    if errors := macro_errors(macros, body.unit):
        raise HTTPException(422, " ".join(errors))
    return macros


@router.put("/barcode/{barcode}", response_model=FoodOut)
def put_by_barcode(
    barcode: str,
    body: FoodCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> FoodOut:
    """Własny produkt dla zeskanowanego kodu, np. przepisany ze zdjęcia etykiety.

    Idempotentne: kluczem jest kod kreskowy, więc powtórzona wysyłka nie tworzy
    duplikatu, tylko zapisuje te same wartości jeszcze raz. Kod oznacza ten sam produkt
    ze sklepu dla wszystkich, więc trafia on do wspólnego katalogu (bez właściciela).
    """
    if not is_valid_ean(barcode):
        raise HTTPException(422, "Nieprawidłowy kod kreskowy.")
    macros = _checked_macros(body)
    food = repo.find_food_by_barcode(db, barcode)
    if food is None:
        food = repo.create_user_food(
            db,
            None,
            barcode,
            body.name,
            body.brand,
            body.serving_g,
            body.unit,
            macros,
            body.origin,
        )
    else:
        repo.update_food(db, food, body.name, body.brand, body.serving_g, body.unit, macros)
    _apply_caffeine(db, user_id, food, body)
    return _food_out(db, user_id, food, cached=True)


async def _label_image(request: Request) -> bytes:
    """Treść żądania jako zdjęcie. Czytana porcjami, żeby limit zadziałał przed końcem wysyłki."""
    too_big = HTTPException(413, "Zdjęcie jest za duże (limit 8 MB).")
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_LABEL_IMAGE_BYTES:
        raise too_big
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_LABEL_IMAGE_BYTES:
            raise too_big
    return bytes(data)


@router.post("/label", response_model=LabelDraftOut)
async def read_label(
    image: bytes = Depends(_label_image),
    db: Session = Depends(get_db),
    ai: AiRouter = Depends(get_ai_router),
    user_id: int = Depends(current_user_id),
) -> LabelDraftOut:
    """Zdjęcie etykiety -> szkic wartości do formularza. Zapis robi dopiero użytkownik.

    Model przepisuje tabelę, a zakresy i spójność sprawdza kod (`core/label.py`).
    """
    if image_mime(image) is None:
        raise HTTPException(415, "To nie jest zdjęcie (JPEG, PNG, WebP albo HEIC).")
    try:
        result, _ = await run_logged(
            db, user_id, ai, Task.LABEL_TO_FOOD, LABEL_PROMPT, LabelExtract, [image]
        )
    except AllProvidersFailed as exc:
        log.warning("Odczyt etykiety nieudany: %s", exc)
        status, message = AI_FAILURES[exc.kind]
        raise HTTPException(status, message) from exc

    draft = label_draft(result.data.model_dump())
    if draft.found == 0:
        raise HTTPException(
            422,
            "Nie widzę na zdjęciu tabeli wartości odżywczych na 100 g lub 100 ml. "
            "Zrób zdjęcie samej tabeli albo wpisz wartości ręcznie.",
        )
    return LabelDraftOut(
        name=draft.name,
        brand=draft.brand,
        serving_g=draft.serving_g,
        unit=draft.unit,
        per_100=Per100(**draft.macros),
        warnings=draft.warnings,
    )


@router.put("/custom/{client_id}", response_model=FoodOut)
def put_custom(
    client_id: uuid.UUID,
    body: FoodCreate,
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> FoodOut:
    """Własny produkt bez kodu kreskowego (np. obiad domowy, produkt z wagi w sklepie).

    Identyfikator nadaje telefon, więc zapis może czekać w kolejce offline,
    a powtórzona wysyłka poprawia ten sam produkt zamiast tworzyć drugi. Produkt jest
    prywatny; identyfikator zajęty przez inne konto albo produkt wbudowany to 404.
    """
    macros = _checked_macros(body)
    food = repo.find_food_by_client_id(db, client_id)
    if food is not None and food.owner_id != user_id:
        raise HTTPException(404, "Nie ma takiego produktu.")
    if food is None:
        food = repo.create_user_food(
            db,
            user_id,
            None,
            body.name,
            body.brand,
            body.serving_g,
            body.unit,
            macros,
            body.origin,
            client_id=client_id,
        )
    else:
        repo.update_food(db, food, body.name, body.brand, body.serving_g, body.unit, macros)
    _apply_caffeine(db, user_id, food, body)
    return _food_out(db, user_id, food, cached=True)


# ---------- wyszukiwanie, ostatnie, ulubione ----------


class SearchOut(BaseModel):
    foods: list[FoodOut]


class OffHitOut(BaseModel):
    barcode: str
    name: str
    brand: str | None
    kcal: float | None  # na 100 g lub 100 ml
    unit: Literal["g", "ml"]
    store: str | None = None  # duża sieć, z której jest produkt (12.12.2026)


class RecentOut(BaseModel):
    food: FoodOut
    last_amount: float
    last_slot: str


class FavoriteIn(BaseModel):
    favorite: bool


@router.get("/search", response_model=SearchOut)
def search(
    q: str = Query(max_length=100),
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> SearchOut:
    """Wyszukiwanie w katalogu wspólnym i własnych produktach konta.

    Szybkie, więc może działać przy każdym znaku.
    """
    ids = rank(q, repo.search_candidates(db, user_id), limit=30)
    return SearchOut(foods=foods_out(db, user_id, repo.foods_by_ids(db, user_id, ids)))


@router.get("/search/off", response_model=list[OffHitOut])
def search_off(
    q: str = Query(min_length=2, max_length=100),
    searcher: OffSearcher = Depends(get_off_searcher),
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> list[OffHitOut]:
    """Wyszukiwanie w Open Food Facts. Produkt zapisuje się dopiero po wybraniu (po kodzie).

    Marka w zapytaniu („chleb tostowy pano”) idzie do filtra marki, bo baza szuka słów
    tylko w nazwie. Gdy z nazwą jest mało (Pano nazywa chleb „Tost”), drugie zapytanie
    pyta o samą markę, o ile pozwala limit (`core/stores.py`, dokumentacja 4.8).
    """
    if not search_limiter.allow(time.monotonic()):
        raise HTTPException(
            429, "Open Food Facts pozwala na kilka wyszukiwań na minutę. Spróbuj za chwilę."
        )
    eaten = repo.eaten_brands(db, user_id)
    split = split_query(q.strip(), eaten)
    brands = split.brands or ((split.store,) if split.store and not split.text else ())
    variants = tuple(v for brand in brands for v in brand_variants(brand))
    try:
        payload = searcher(split.text if brands or split.text else q.strip(), variants)
        hits = parse_search(payload, is_valid_ean)
        few = len(hits) < BRAND_FEW and variants and split.text
        if few and search_limiter.allow(time.monotonic()):
            seen = {hit.barcode for hit in hits}
            more = parse_search(searcher("", variants), is_valid_ean)
            hits += [hit for hit in more if hit.barcode not in seen]
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Open Food Facts nie odpowiada. Spróbuj ponownie.") from exc
    stores = [store_of(hit.brands, hit.stores) for hit in hits]
    order = order_hits(
        split.text or q,
        [
            Hit(hit.name, hit.brands, store, hit.polish)
            for hit, store in zip(hits, stores, strict=True)
        ],
        eaten,
        split.store,
    )
    return [
        OffHitOut(
            barcode=hits[i].barcode,
            name=hits[i].name,
            brand=hits[i].brand,
            kcal=hits[i].kcal,
            unit=hits[i].unit,
            store=stores[i],
        )
        for i in order[:OFF_RESULTS]
    ]


class GenericHitOut(BaseModel):
    fdc_id: int
    name: str  # po polsku
    description: str  # opis USDA
    kcal: float  # na 100 g
    protein_g: float | None
    fat_g: float | None
    carbs_g: float | None


class GenericIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)


@router.get("/search/generic", response_model=list[GenericHitOut])
async def search_generic(
    q: str = Query(min_length=3, max_length=100),
    db: Session = Depends(get_db),
    fdc: FdcClient = Depends(get_fdc_client),
    ai: AiRouter = Depends(get_ai_router),
    user_id: int = Depends(current_user_id),
) -> list[GenericHitOut]:
    """Produkty podstawowe (warzywa, mięso, kasze) z tabel USDA, z polskimi nazwami."""
    try:
        hits = await generic_search.search(db, user_id, q.strip(), fdc, ai)
    except generic_search.TranslationUnavailable as exc:
        raise HTTPException(
            503, "Wyszukiwanie produktów podstawowych chwilowo nie działa."
        ) from exc
    except FdcRateLimited as exc:
        raise HTTPException(429, FDC_LIMIT_MESSAGE) from exc
    except FdcError as exc:
        raise HTTPException(502, "Tabele produktów nie odpowiadają. Spróbuj za chwilę.") from exc
    return [
        GenericHitOut(
            fdc_id=hit.record.fdc_id,
            name=hit.name,
            description=hit.record.description,
            kcal=hit.record.kcal,
            protein_g=hit.record.macros.get("protein_g"),
            fat_g=hit.record.macros.get("fat_g"),
            carbs_g=hit.record.macros.get("carbs_g"),
        )
        for hit in hits
    ]


@router.put("/generic/{fdc_id}", response_model=FoodOut)
def put_generic(
    fdc_id: int,
    body: GenericIn,
    db: Session = Depends(get_db),
    fdc: FdcClient = Depends(get_fdc_client),
    user_id: int = Depends(current_user_id),
) -> FoodOut:
    """Produkt podstawowy wybrany w wyszukiwarce: zapis z wartościami i witaminami z USDA.

    Kluczem jest rekord USDA, więc powtórny wybór (albo powtórzone żądanie) zwraca ten sam
    produkt. Wartości to średnie z tabel (`reference`), a nie etykieta.
    """
    food = repo.find_generic_food(db, fdc_id)
    if food is not None:
        return _food_out(db, user_id, food, cached=True)
    try:
        record = fdc.food(fdc_id)
    except FdcRateLimited as exc:
        raise HTTPException(429, FDC_LIMIT_MESSAGE) from exc
    except FdcError as exc:
        raise HTTPException(502, "Tabele produktów nie odpowiadają. Spróbuj za chwilę.") from exc
    if record.kcal is None:
        raise HTTPException(422, "Ten rekord nie ma kalorii. Wybierz inny.")
    food = repo.create_generic_food(
        db, body.name.strip(), record.description[:255], {"kcal": record.kcal, **record.macros}
    )
    micros_fill.apply_record(db, food, record)
    return _food_out(db, user_id, food, cached=False)


@router.get("/recent", response_model=list[RecentOut])
def recent(
    db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> list[RecentOut]:
    """Ostatnio jedzone produkty z ostatnią ilością: najszybsza droga do powtórki."""
    found = repo.recent_foods(db, user_id)
    foods = foods_out(db, user_id, [food for food, _ in found])
    return [
        RecentOut(food=food, last_amount=entry.amount, last_slot=entry.meal_slot)
        for food, (_, entry) in zip(foods, found, strict=True)
    ]


class DrinkOut(BaseModel):
    food: FoodOut
    last_amount: float | None  # ilość z ostatniego razu; woda bez historii: brak


@router.get("/drinks", response_model=list[DrinkOut])
def drinks(
    db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> list[DrinkOut]:
    """Napoje do kafelka Płyny (08.12.2026): woda zawsze pierwsza, potem ostatnio pite.

    Przy pierwszym wywołaniu serwer zakłada produkt „Woda” (`repo.water_food`).
    """
    water = repo.water_food(db)
    picks = recent_drinks(
        ({"food_id": e.food_id, "amount": e.amount} for e in repo.drink_entries(db, user_id)),
        water.id,
    )
    found = repo.foods_by_ids(db, user_id, [food_id for food_id, _ in picks])
    foods = {food.id: food for food in foods_out(db, user_id, found)}
    return [
        DrinkOut(food=foods[food_id], last_amount=amount)
        for food_id, amount in picks
        if food_id in foods
    ]


class CaffeineSourceOut(BaseModel):
    food: FoodOut
    amount: float  # ilość z ostatniego razu albo typowa porcja
    caffeine_mg: float  # kofeina w tej ilości


@router.get("/caffeine-sources", response_model=list[CaffeineSourceOut])
def caffeine_source_list(
    db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> list[CaffeineSourceOut]:
    """Źródła kofeiny do kafelka Kofeina (09.12.2026): ostatnio pite i jedzone produkty
    z kofeiną, potem kawa, espresso, herbata i energetyk zakładane przez serwer."""
    builtins = repo.builtin_caffeine_foods(db)
    picks = caffeine_sources(
        (
            {"food_id": e.food_id, "amount": e.amount, "caffeine_mg": entry_caffeine(e.micros)}
            for e in repo.recent_entries(db, user_id)
        ),
        [(food.id, amount) for food, amount in builtins],
    )
    found = repo.foods_by_ids(db, user_id, [food_id for food_id, _ in picks])
    foods = {food.id: food for food in foods_out(db, user_id, found)}
    out = []
    for food_id, amount in picks:
        if food_id not in foods:
            continue
        food = foods[food_id]
        per_100 = next((m.amount_per_100g for m in food.micros if m.nutrient_id == CAFFEINE), None)
        if per_100 is None:
            continue  # produkt stracił kofeinę (poprawka etykiety): nie jest już źródłem
        out.append(CaffeineSourceOut(food=food, amount=amount, caffeine_mg=per_100 * amount / 100))
    return out


@router.get("/favorites", response_model=list[FoodOut])
def favorites(
    db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> list[FoodOut]:
    return foods_out(db, user_id, repo.favorite_foods(db, user_id))


@router.put("/{food_id}/favorite", response_model=FoodOut)
def put_favorite(
    food_id: int,
    body: FavoriteIn,
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> FoodOut:
    """Dodaje do ulubionych albo usuwa z nich. Idempotentne (stan, nie przełącznik)."""
    food = repo.set_favorite(db, user_id, _get_food(db, user_id, food_id), body.favorite)
    return _food_out(db, user_id, food, cached=True)


# ---------- dopasowanie do tabeli USDA (etap 6) ----------


class NutrientOut(BaseModel):
    id: str
    name_pl: str
    unit: str
    group: str  # vitamin | mineral
    rda: float | None  # referencyjne spożycie z etykiet UE (RWS)


@router.get("/nutrients", response_model=list[NutrientOut])
def nutrients(db: Session = Depends(get_db)) -> list[NutrientOut]:
    """Słownik mikroskładników (nazwy i jednostki do wyświetlania)."""
    return [
        NutrientOut(id=n.id, name_pl=n.name_pl, unit=n.unit, group=n.grp, rda=n.rda)
        for n in repo.nutrients(db)
    ]


class FdcCandidateOut(BaseModel):
    fdc_id: int
    description: str
    data_type: str
    kcal: float | None
    micros_count: int  # ile z 20 mikroskładników ma rekord
    score: float  # dopasowanie słów do zapytania, 0–1


class FdcSearchOut(BaseModel):
    query: str
    candidates: list[FdcCandidateOut]
    suggested_id: int | None  # najlepszy kandydat; wybór i tak zatwierdza użytkownik


class FdcChoiceIn(BaseModel):
    fdc_id: int


FDC_LIMIT_MESSAGE = (
    "Wyczerpany limit zapytań do tabel USDA (klucz demonstracyjny: ok. 10 na godzinę). "
    "Dodaj własny darmowy klucz FDC_API_KEY w .env albo spróbuj za godzinę."
)
SUGGEST_THRESHOLD = 0.5  # od tej oceny kandydat jest podpowiadany


async def _fdc_query(db: Session, user_id: int, food: Food, ai: AiRouter) -> str:
    try:
        return await micros_fill.query_for(db, user_id, food, ai)
    except micros_fill.QueryUnavailable as exc:
        raise HTTPException(
            503, "Nie udało się przetłumaczyć nazwy. Wpisz zapytanie po angielsku."
        ) from exc


@router.get("/{food_id}/fdc", response_model=FdcSearchOut)
async def fdc_candidates(
    food_id: int,
    q: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
    fdc: FdcClient = Depends(get_fdc_client),
    ai: AiRouter = Depends(get_ai_router),
    user_id: int = Depends(current_user_id),
) -> FdcSearchOut:
    """Kandydaci z tabeli USDA dla produktu. Nic nie zapisuje."""
    food = await run_in_threadpool(_get_food, db, user_id, food_id)
    query = (q or "").strip() or await _fdc_query(db, user_id, food, ai)
    try:
        found = await run_in_threadpool(fdc.search, query)
    except FdcRateLimited as exc:
        raise HTTPException(429, FDC_LIMIT_MESSAGE) from exc
    except FdcError as exc:
        raise HTTPException(502, "Tabele USDA nie odpowiadają. Spróbuj za chwilę.") from exc
    by_id = {f.fdc_id: f for f in found}
    ranked = rank_fdc(query, [(f.fdc_id, f.description) for f in found])
    suggested = ranked[0][0] if ranked and ranked[0][1] >= SUGGEST_THRESHOLD else None
    return FdcSearchOut(
        query=query,
        candidates=[
            FdcCandidateOut(
                fdc_id=fdc_id,
                description=by_id[fdc_id].description,
                data_type=by_id[fdc_id].data_type,
                kcal=by_id[fdc_id].kcal,
                micros_count=len(by_id[fdc_id].micros),
                score=score,
            )
            for fdc_id, score in ranked
        ],
        suggested_id=suggested,
    )


@router.put("/{food_id}/fdc", response_model=FoodOut)
def fdc_choose(
    food_id: int,
    body: FdcChoiceIn,
    db: Session = Depends(get_db),
    fdc: FdcClient = Depends(get_fdc_client),
    user_id: int = Depends(current_user_id),
) -> FoodOut:
    """Zatwierdzone dopasowanie: mikroskładniki produktu z rekordu USDA (idempotentne).

    Produkt bez kodu (banan) dostaje źródło `reference`, paczkowany (z kodem) `estimated`:
    dziedziczy wartości z produktu podstawowego, który go przypomina.
    """
    food = _get_food(db, user_id, food_id)
    try:
        record = fdc.food(body.fdc_id)
    except FdcRateLimited as exc:
        raise HTTPException(429, FDC_LIMIT_MESSAGE) from exc
    except FdcError as exc:
        raise HTTPException(502, "Tabele USDA nie odpowiadają. Spróbuj za chwilę.") from exc
    micros_fill.apply_record(db, food, record)
    # Od 18.11.2026 automatycznie, bez osobnej akcji; tylko wpisy tego konta.
    micros_fill.backfill_entries(db, food, user_id)
    return _food_out(db, user_id, food, cached=True)


class BackfillOut(BaseModel):
    updated: int  # ile wpisów dostało brakujące mikroskładniki


@router.post("/{food_id}/micros/backfill", response_model=BackfillOut)
def backfill_micros(
    food_id: int, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> BackfillOut:
    """Uzupełnia brakujące witaminy i minerały we wcześniejszych wpisach konta z tym produktem.

    Świadoma decyzja użytkownika (dokumentacja 8: „przelicz wpisy"), nie efekt dopasowania.
    Kalorie i makro wpisów pozostają zamrożone; dodawane są tylko brakujące składniki.
    Idempotentne: drugie wywołanie nie ma już czego dodać.
    """
    food = _get_food(db, user_id, food_id)
    return BackfillOut(updated=micros_fill.backfill_entries(db, food, user_id))


@router.delete("/{food_id}/fdc", response_model=FoodOut)
def fdc_remove(
    food_id: int, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> FoodOut:
    """Usuwa dopasowanie i mikroskładniki z tabeli (z etykiety zostają)."""
    food = _get_food(db, user_id, food_id)
    repo.set_food_micros(db, food, micros_fill.kept_micros(db, food), None, None)
    # Automat nie dopasuje produktu ponownie wbrew decyzji użytkownika.
    food.fdc_checked_at = datetime.now(UTC)
    db.commit()
    return _food_out(db, user_id, food, cached=True)


@router.get("/{food_id}", response_model=FoodOut)
def get_food(
    food_id: int, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> FoodOut:
    return _food_out(db, user_id, _get_food(db, user_id, food_id), cached=True)


@router.put("/{food_id}", response_model=FoodOut)
def update_food(
    food_id: int,
    body: FoodUpdate,
    db: Session = Depends(get_db),
    user_id: int = Depends(current_user_id),
) -> FoodOut:
    """Poprawka wartości według etykiety. Idempotentne: ten sam zapis można wysłać ponownie."""
    food = _get_food(db, user_id, food_id)
    macros = _checked_macros(body)
    repo.update_food(db, food, body.name, body.brand, body.serving_g, body.unit, macros)
    _apply_caffeine(db, user_id, food, body)
    return _food_out(db, user_id, food, cached=True)


@router.post("/{food_id}/verify", response_model=FoodOut)
def verify_food(
    food_id: int, db: Session = Depends(get_db), user_id: int = Depends(current_user_id)
) -> FoodOut:
    """Wartości zgadzają się z etykietą: produkt zostaje oznaczony jako zweryfikowany."""
    food = _get_food(db, user_id, food_id)
    return _food_out(db, user_id, repo.mark_food_verified(db, food), cached=True)
