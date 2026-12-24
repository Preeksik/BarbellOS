"""Operacje na bazie używane przez endpointy. Bez logiki obliczeniowej (ta jest w core/)."""

import uuid
from collections.abc import Iterable
from datetime import UTC, date, datetime

from sqlalchemy import ColumnElement, delete, func, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.ai_cost import call_cost
from app.core.caffeine import BUILTIN_DRINKS, CAFFEINE
from app.core.fluids import DRINKS_SLOT, WATER_CLIENT_ID, WATER_NAME, WATER_PER_100
from app.core.health_ingest import Sample
from app.core.nutrients import MACRO_KEYS, fill_implied_zeros
from app.core.search import Candidate, words
from app.core.targets import TargetRow
from app.db.models import (
    AiRun,
    AppUser,
    CaffeineDose,
    DailyTarget,
    Food,
    FoodNutrient,
    HealthSample,
    MealEntry,
    MealTemplate,
    MealTemplateItem,
    Nutrient,
    Supplement,
    SupplementIntake,
    SupplementNutrient,
    UserFoodFavorite,
)
from app.off.client import FoodDraft


def _utc_naive(dt: datetime) -> datetime:
    """Klucz porównania niezależny od bazy (SQLite zwraca daty bez strefy)."""
    return dt.astimezone(UTC).replace(tzinfo=None) if dt.tzinfo else dt


def upsert_health_samples(db: Session, user_id: int, samples: Iterable[Sample]) -> tuple[int, int]:
    """Wstawia nowe próbki konta i aktualizuje istniejące. Zwraca (wstawione, zaktualizowane)."""
    samples = list(samples)
    if not samples:
        return 0, 0
    kind, source = samples[0].type, samples[0].source
    starts = [s.starts_at for s in samples]
    existing = {
        _utc_naive(row.starts_at): row
        for row in db.scalars(
            select(HealthSample).where(
                HealthSample.user_id == user_id,
                HealthSample.type == kind,
                HealthSample.source == source,
                HealthSample.starts_at >= min(starts),
                HealthSample.starts_at <= max(starts),
            )
        )
    }
    new_rows: list[dict] = []
    updated = 0
    for s in samples:
        row = existing.get(_utc_naive(s.starts_at))
        if row is None:
            new_rows.append(
                {
                    "user_id": user_id,
                    "type": s.type,
                    "starts_at": s.starts_at,
                    "source": s.source,
                    "ends_at": s.ends_at,
                    "value": s.value,
                    "label": s.label,
                    "unit": s.unit,
                }
            )
            continue
        if (row.value, row.label, row.unit) != (s.value, s.label, s.unit):
            updated += 1
        row.ends_at, row.value, row.label, row.unit = s.ends_at, s.value, s.label, s.unit
    if new_rows:
        db.execute(insert(HealthSample), new_rows)
    db.commit()
    return len(new_rows), updated


def health_summary(db: Session, user_id: int) -> list[dict]:
    rows = db.execute(
        select(
            HealthSample.type,
            func.count(),
            func.max(HealthSample.starts_at),
            func.max(HealthSample.received_at),
        )
        .where(HealthSample.user_id == user_id)
        .group_by(HealthSample.type)
    ).all()
    out = []
    for kind, count, last_start, last_received in rows:
        last = db.scalars(
            select(HealthSample)
            .where(
                HealthSample.user_id == user_id,
                HealthSample.type == kind,
                HealthSample.starts_at == last_start,
            )
            .limit(1)
        ).first()
        out.append(
            {
                "type": kind,
                "count": count,
                "last_starts_at": last_start,
                "last_value": last.value if last else None,
                "last_label": last.label if last else None,
                "unit": last.unit if last else None,
                "source": last.source if last else None,
                "last_received_at": last_received,
            }
        )
    return sorted(out, key=lambda r: r["type"])


# ---------- produkty: wspólny katalog i prywatne produkty kont (etap 8, krok 3) ----------


def food_visible(user_id: int) -> ColumnElement[bool]:
    """Warunek: produkt wspólny albo prywatny tego konta. Cudzy prywatny nie istnieje."""
    return Food.owner_id.is_(None) | (Food.owner_id == user_id)


def visible_food(db: Session, user_id: int, food_id: int) -> Food | None:
    return db.scalars(select(Food).where(Food.id == food_id, food_visible(user_id))).first()


def find_food_by_barcode(db: Session, barcode: str) -> Food | None:
    return db.scalars(select(Food).where(Food.barcode == barcode)).first()


def food_micros(db: Session, food_id: int) -> list[FoodNutrient]:
    return list(db.scalars(select(FoodNutrient).where(FoodNutrient.food_id == food_id)))


def nutrient_ids(db: Session) -> set[str]:
    return set(db.scalars(select(Nutrient.id)))


def nutrients(db: Session) -> list[Nutrient]:
    return list(db.scalars(select(Nutrient)))


MICRO_GROUPS = ("vitamin", "mineral")


def micro_nutrients(db: Session) -> list[Nutrient]:
    """Witaminy i minerały: bez kofeiny (grupa `other`), która ma własny kafelek (08.12.2026)."""
    return list(db.scalars(select(Nutrient).where(Nutrient.grp.in_(MICRO_GROUPS))))


def set_food_micros(
    db: Session,
    food: Food,
    micros: dict[str, tuple[float, str]],
    fdc_id: int | None,
    fdc_description: str | None,
) -> Food:
    """Zastępuje mikroskładniki produktu (z etykiety zostają, jeśli były pewniejsze).

    `micros` to wynik `core.micros.merge_micros`: {składnik: (ilość na 100 g, źródło)}.
    """
    known = nutrient_ids(db)
    db.execute(delete(FoodNutrient).where(FoodNutrient.food_id == food.id))
    db.add_all(
        FoodNutrient(food_id=food.id, nutrient_id=nid, amount_per_100g=amount, source=source)
        for nid, (amount, source) in micros.items()
        if nid in known
    )
    food.fdc_id, food.fdc_description = fdc_id, fdc_description
    db.commit()
    return food


def entries_of_food(db: Session, food_id: int, user_id: int) -> list[MealEntry]:
    """Wpisy konta z tym produktem. Produkt bywa wspólny, wpisy nigdy."""
    return list(
        db.scalars(
            select(MealEntry).where(MealEntry.food_id == food_id, MealEntry.user_id == user_id)
        )
    )


def meal_entries_between(db: Session, user_id: int, start: date, end: date) -> list[MealEntry]:
    """Wpisy konta z dni od `start` do `end` włącznie."""
    return list(
        db.scalars(
            select(MealEntry)
            .where(MealEntry.user_id == user_id, MealEntry.date >= start, MealEntry.date <= end)
            .order_by(MealEntry.date, MealEntry.created_at)
        )
    )


def save_food_draft(db: Session, draft: FoodDraft) -> Food:
    food = Food(
        kind="packaged",
        barcode=draft.barcode,
        name=draft.name,
        brand=draft.brand,
        category=draft.category,
        serving_g=draft.serving_g,
        unit=draft.unit,
        origin="off",
        macro_source="label",
        source_updated_at=draft.source_updated_at,
        fetched_at=datetime.now(UTC),
        raw=draft.raw,
        **fill_implied_zeros(draft.macros),
    )
    db.add(food)
    db.flush()
    known = set(db.scalars(select(Nutrient.id)))
    for nutrient_id, amount in draft.micros.items():
        # Mikroskładnik spoza słownika pomijamy: słownik wgrywa się z seed/nutrients.json.
        if nutrient_id in known:
            db.add(
                FoodNutrient(
                    food_id=food.id, nutrient_id=nutrient_id, amount_per_100g=amount, source="label"
                )
            )
    db.commit()
    return food


def update_food(
    db: Session,
    food: Food,
    name: str,
    brand: str | None,
    serving_g: float | None,
    unit: str,
    macros: dict[str, float | None],
) -> Food:
    """Zapisuje wartości wpisane przez użytkownika. Produkt staje się zweryfikowany.

    Oryginalna odpowiedź źródła zostaje w `food.raw`, więc poprawkę da się porównać.
    Wpisy w dzienniku nie zmieniają się wstecz: przechowują własne, zamrożone wartości.
    """
    food.name, food.brand, food.serving_g, food.unit = name, brand, serving_g, unit
    for key in MACRO_KEYS:
        setattr(food, key, macros.get(key))
    food.macro_source = "user"
    food.verified_at = datetime.now(UTC)
    db.commit()
    return food


def create_user_food(
    db: Session,
    owner_id: int | None,
    barcode: str | None,
    name: str,
    brand: str | None,
    serving_g: float | None,
    unit: str,
    macros: dict[str, float | None],
    origin: str,
    client_id: uuid.UUID | None = None,
) -> Food:
    """Produkt, którego nie było w żadnym źródle: wartości wpisał albo zatwierdził użytkownik.

    `origin` mówi, skąd wziął się szkic: `user` (wpisany ręcznie) albo `ai_label`
    (odczytany ze zdjęcia etykiety). W obu przypadkach wartości zatwierdził człowiek,
    więc `macro_source` to `user`, a produkt jest od razu zweryfikowany.

    `owner_id`: konto dla produktu bez kodu, None dla produktu z kodem (wspólny katalog).
    """
    food = Food(
        owner_id=owner_id,
        kind="packaged",
        barcode=barcode,
        name=name,
        brand=brand,
        serving_g=serving_g,
        unit=unit,
        origin=origin,
        macro_source="user",
        verified_at=datetime.now(UTC),
        client_id=client_id,
        **{key: macros.get(key) for key in MACRO_KEYS},
    )
    db.add(food)
    db.commit()
    return food


def find_generic_food(db: Session, fdc_id: int) -> Food | None:
    """Produkt podstawowy zapisany z wyszukiwarki z tego rekordu USDA (bez kodu kreskowego)."""
    return db.scalars(
        select(Food).where(Food.origin == "fdc", Food.fdc_id == fdc_id, Food.barcode.is_(None))
    ).first()


def create_generic_food(
    db: Session, name: str, name_en: str, macros: dict[str, float | None]
) -> Food:
    """Produkt podstawowy z tabel USDA (wyszukiwarka, 19.11.2026).

    Wartości to średnie z analiz (`reference`), nie etykieta, więc produkt nie jest
    „zweryfikowany". Brak wartości w rekordzie zostaje NULL (AGENTS.md, zasada 7).
    """
    food = Food(
        kind="generic",
        name=name,
        name_en=name_en,
        unit="g",
        origin="fdc",
        macro_source="reference",
        fetched_at=datetime.now(UTC),
        **{key: macros.get(key) for key in MACRO_KEYS},
    )
    db.add(food)
    db.commit()
    return food


def food_from_estimate(
    db: Session,
    user_id: int,
    name: str,
    per_100: dict[str, float | None],
    micros_per_100: dict[str, tuple[float, str]],
) -> Food:
    """Produkt z szacunku AI (22.11.2026): to, co oszacowano raz, da się zapisać i dodać znowu.

    Ta sama nazwa (bez wielkości liter i polskich znaków) to ten sam produkt, więc kolejny
    szacunek „pączka z polewą" nie tworzy duplikatu, tylko odświeża wartości, dopóki są
    szacunkiem. Wartości poprawione przez użytkownika (`macro_source = user`) zostają, a
    mikroskładniki dopasowane już z tabeli USDA też. Szacunki są prywatne: ta sama nazwa na
    dwóch kontach to dwa produkty.
    """
    key = " ".join(words(name))
    existing = next(
        (
            food
            for food in db.scalars(
                select(Food).where(Food.origin == "ai", Food.owner_id == user_id)
            )
            if " ".join(words(food.name)) == key
        ),
        None,
    )
    if existing is not None:
        if existing.macro_source == "estimated":
            for macro in MACRO_KEYS:
                setattr(existing, macro, per_100.get(macro))
        if not food_micros(db, existing.id):
            set_food_micros(db, existing, micros_per_100, existing.fdc_id, existing.fdc_description)
        db.commit()
        return existing
    food = Food(
        owner_id=user_id,
        kind="generic",
        name=name[:255],
        unit="g",
        origin="ai",
        macro_source="estimated",
        **{macro: per_100.get(macro) for macro in MACRO_KEYS},
    )
    db.add(food)
    db.commit()
    if micros_per_100:
        set_food_micros(db, food, micros_per_100, None, None)
    return food


def find_food_by_client_id(db: Session, client_id: uuid.UUID) -> Food | None:
    """Produkt o tym identyfikatorze, także wbudowany albo cudzy: właściciela sprawdza wołający."""
    return db.scalars(select(Food).where(Food.client_id == client_id)).first()


def set_favorite(db: Session, user_id: int, food: Food, favorite: bool) -> Food:
    """Idempotentne: ponowne dodanie do ulubionych nie zmienia daty dodania."""
    row = db.get(UserFoodFavorite, (user_id, food.id))
    if favorite and row is None:
        db.add(UserFoodFavorite(user_id=user_id, food_id=food.id))
    elif not favorite and row is not None:
        db.delete(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()  # równoległe żądanie dodało gwiazdkę pierwsze
    return food


def favorite_foods(db: Session, user_id: int) -> list[Food]:
    return list(
        db.scalars(
            select(Food)
            .join(UserFoodFavorite, UserFoodFavorite.food_id == Food.id)
            .where(UserFoodFavorite.user_id == user_id, food_visible(user_id))
            .order_by(UserFoodFavorite.created_at.desc())
        )
    )


def favorite_ids(db: Session, user_id: int, food_ids: Iterable[int]) -> set[int]:
    """Które z podanych produktów konto ma w ulubionych (jedno zapytanie na całą listę)."""
    ids = list(food_ids)
    if not ids:
        return set()
    return set(
        db.scalars(
            select(UserFoodFavorite.food_id).where(
                UserFoodFavorite.user_id == user_id, UserFoodFavorite.food_id.in_(ids)
            )
        )
    )


def water_food(db: Session) -> Food:
    """Produkt „Woda” dla kafelka Płyny (08.12.2026), zakładany przy pierwszej potrzebie.
    Jeden dla wszystkich kont (`owner_id` puste), jak wbudowane napoje z kofeiną.

    Stały `client_id` chroni przed drugą wodą także przy dwóch równoczesnych żądaniach.
    Wartości są z tabel (`reference`), a `fdc_checked_at` mówi automatowi witamin, żeby
    nie szukał wody w USDA przy każdym wpisie.
    """
    food = find_food_by_client_id(db, WATER_CLIENT_ID)
    if food is not None:
        return food
    now = datetime.now(UTC)
    food = Food(
        kind="generic",
        name=WATER_NAME,
        unit="ml",
        origin="user",
        macro_source="reference",
        verified_at=now,
        fdc_checked_at=now,
        client_id=WATER_CLIENT_ID,
        **WATER_PER_100,
    )
    db.add(food)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()  # równoległe żądanie założyło wodę pierwsze
        food = find_food_by_client_id(db, WATER_CLIENT_ID)
        assert food is not None
    return food


def builtin_caffeine_foods(db: Session) -> list[tuple[Food, float]]:
    """Wbudowane napoje z kofeiną (09.12.2026) z typową porcją, zakładane przy pierwszej
    potrzebie jak woda. Kofeina jest mikroskładnikiem produktu, więc wpis ją zamraża."""
    out = []
    for drink in BUILTIN_DRINKS:
        food = find_food_by_client_id(db, drink.client_id)
        if food is None:
            now = datetime.now(UTC)
            food = Food(
                kind="generic",
                name=drink.name,
                unit="ml",
                origin="user",
                macro_source=drink.source,
                verified_at=now,
                fdc_checked_at=now,  # automat witamin nie szuka ich w USDA
                client_id=drink.client_id,
                **drink.per_100,
            )
            db.add(food)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()  # równoległe żądanie założyło produkt pierwsze
                food = find_food_by_client_id(db, drink.client_id)
                assert food is not None
            else:
                set_food_micros(db, food, {CAFFEINE: (drink.caffeine_mg, drink.source)}, None, None)
        out.append((food, drink.amount_ml))
    return out


def recent_entries(db: Session, user_id: int, limit: int = 300) -> list[MealEntry]:
    """Ostatnie wpisy dziennika konta z produktem, od najnowszego (źródła kofeiny)."""
    return list(
        db.scalars(
            select(MealEntry)
            .where(MealEntry.user_id == user_id, MealEntry.food_id.is_not(None))
            .order_by(MealEntry.created_at.desc())
            .limit(limit)
        )
    )


def caffeine_doses_for_day(db: Session, user_id: int, day: date) -> list[CaffeineDose]:
    """Tabletki i inne dawki kofeiny dnia, od najwcześniejszej."""
    return list(
        db.scalars(
            select(CaffeineDose)
            .where(CaffeineDose.user_id == user_id, CaffeineDose.date == day)
            .order_by(CaffeineDose.taken_at)
        )
    )


def caffeine_doses_between(db: Session, user_id: int, start: date, end: date) -> list[CaffeineDose]:
    """Dawki kofeiny dni od `start` do `end` włącznie (Coach)."""
    return list(
        db.scalars(
            select(CaffeineDose)
            .where(
                CaffeineDose.user_id == user_id,
                CaffeineDose.date >= start,
                CaffeineDose.date <= end,
            )
            .order_by(CaffeineDose.taken_at)
        )
    )


def save_caffeine_dose(
    db: Session,
    user_id: int,
    dose_id: uuid.UUID,
    day: date,
    taken_at: datetime,
    mg: float,
    name: str,
) -> CaffeineDose | None:
    """Dodaje dawkę albo ją zmienia (UUID z telefonu: powtórka niczego nie dubluje).

    None: ten UUID ma dawka innego konta, więc nic nie zostało zapisane.
    """
    dose = db.get(CaffeineDose, dose_id)
    if dose is not None and dose.user_id != user_id:
        return None
    if dose is None:
        dose = CaffeineDose(id=dose_id, user_id=user_id)
        db.add(dose)
    dose.date, dose.taken_at, dose.mg, dose.name = day, taken_at, mg, name
    db.commit()
    return dose


def delete_caffeine_dose(db: Session, user_id: int, dose_id: uuid.UUID) -> bool:
    """Usuwa dawkę. Brak dawki to sukces (powtórka z kolejki); False: dawka innego konta."""
    dose = db.get(CaffeineDose, dose_id)
    if dose is None:
        return True
    if dose.user_id != user_id:
        return False
    db.delete(dose)
    db.commit()
    return True


def drink_entries(db: Session, user_id: int, limit: int = 200) -> list[MealEntry]:
    """Ostatnie wpisy z „Napojów”, od najnowszego: źródło listy napojów w kafelku."""
    return list(
        db.scalars(
            select(MealEntry)
            .where(MealEntry.user_id == user_id, MealEntry.meal_slot == DRINKS_SLOT)
            .order_by(MealEntry.created_at.desc())
            .limit(limit)
        )
    )


def foods_by_ids(db: Session, user_id: int, ids: list[int]) -> list[Food]:
    """Produkty w kolejności podanych identyfikatorów. Cudze prywatne są pomijane."""
    if not ids:
        return []
    query = select(Food).where(Food.id.in_(ids), food_visible(user_id))
    found = {food.id: food for food in db.scalars(query)}
    return [found[food_id] for food_id in ids if food_id in found]


def eaten_brands(db: Session, user_id: int) -> list[str]:
    """Marki produktów z dziennika i ulubionych konta: idą najwyżej w dużej bazie (4.8)."""
    used = select(MealEntry.food_id).where(
        MealEntry.user_id == user_id, MealEntry.food_id.is_not(None)
    )
    starred = select(UserFoodFavorite.food_id).where(UserFoodFavorite.user_id == user_id)
    rows = db.scalars(
        select(Food.brand)
        .where(
            Food.brand.is_not(None),
            food_visible(user_id),
            Food.id.in_(used) | Food.id.in_(starred),
        )
        .distinct()
    )
    return [brand for brand in rows if brand and brand.strip()]


def search_candidates(db: Session, user_id: int) -> list[Candidate]:
    """Produkty widoczne dla konta, z jego gwiazdką i liczbą użyć w jego dzienniku:
    materiał dla `core.search.rank`."""
    uses = dict(
        db.execute(
            select(MealEntry.food_id, func.count())
            .where(MealEntry.user_id == user_id, MealEntry.food_id.is_not(None))
            .group_by(MealEntry.food_id)
        ).all()
    )
    starred = set(
        db.scalars(select(UserFoodFavorite.food_id).where(UserFoodFavorite.user_id == user_id))
    )
    rows = db.execute(select(Food.id, Food.name, Food.brand).where(food_visible(user_id))).all()
    return [
        Candidate(
            id=food_id,
            name=name,
            brand=brand,
            favorite=food_id in starred,
            uses=uses.get(food_id, 0),
        )
        for food_id, name, brand in rows
    ]


def recent_foods(db: Session, user_id: int, limit: int = 20) -> list[tuple[Food, MealEntry]]:
    """Ostatnio jedzone produkty, każdy raz, z ostatnim wpisem (ilość, posiłek)."""
    latest: dict[int, MealEntry] = {}
    entries = db.scalars(
        select(MealEntry)
        .where(MealEntry.user_id == user_id, MealEntry.food_id.is_not(None))
        .order_by(MealEntry.created_at.desc())
        .limit(limit * 10)
    )
    for entry in entries:
        latest.setdefault(entry.food_id, entry)
        if len(latest) >= limit:
            break
    foods = {food.id: food for food in foods_by_ids(db, user_id, list(latest))}
    return [(foods[food_id], entry) for food_id, entry in latest.items() if food_id in foods]


def mark_food_verified(db: Session, food: Food) -> Food:
    """Użytkownik potwierdził, że wartości zgadzają się z etykietą."""
    food.verified_at = datetime.now(UTC)
    db.commit()
    return food


# ---------- cele dzienne ----------


def target_versions(db: Session, user_id: int) -> list[date]:
    return list(
        db.scalars(select(DailyTarget.date_from).where(DailyTarget.user_id == user_id).distinct())
    )


def target_rows(db: Session, user_id: int, date_from: date) -> list[TargetRow]:
    return [
        TargetRow(row.nutrient_id, row.min, row.max)
        for row in db.scalars(
            select(DailyTarget).where(
                DailyTarget.user_id == user_id, DailyTarget.date_from == date_from
            )
        )
    ]


def replace_targets(db: Session, user_id: int, date_from: date, rows: list[TargetRow]) -> None:
    """Zastępuje cele konta z danej daty. Inne wersje (wcześniejsze i późniejsze) zostają."""
    db.execute(
        delete(DailyTarget).where(
            DailyTarget.user_id == user_id, DailyTarget.date_from == date_from
        )
    )
    db.add_all(
        DailyTarget(
            user_id=user_id,
            date_from=date_from,
            nutrient_id=row.nutrient_id,
            min=row.low,
            max=row.high,
        )
        for row in rows
    )
    db.commit()


# ---------- zapisane posiłki ----------


def list_meals(
    db: Session, user_id: int
) -> list[tuple[MealTemplate, list[tuple[MealTemplateItem, Food]]]]:
    meals = list(
        db.scalars(
            select(MealTemplate).where(MealTemplate.user_id == user_id).order_by(MealTemplate.name)
        )
    )
    rows = db.execute(
        select(MealTemplateItem, Food)
        .join(Food, Food.id == MealTemplateItem.food_id)
        .where(MealTemplateItem.meal_id.in_([meal.id for meal in meals]))
        .order_by(MealTemplateItem.meal_id, MealTemplateItem.position)
    ).all()
    items: dict[uuid.UUID, list[tuple[MealTemplateItem, Food]]] = {}
    for item, food in rows:
        items.setdefault(item.meal_id, []).append((item, food))
    return [(meal, items.get(meal.id, [])) for meal in meals]


def save_meal(
    db: Session,
    user_id: int,
    meal_id: uuid.UUID,
    name: str,
    items: list[tuple[int, float]],
    as_dish: bool | None = None,
) -> MealTemplate | None:
    """Tworzy zestaw albo zastępuje jego nazwę i skład (idempotentne).

    None: ten UUID ma posiłek innego konta, więc nic nie zostało zapisane.
    """
    meal = db.get(MealTemplate, meal_id)
    if meal is not None and meal.user_id != user_id:
        return None
    if meal is None:
        meal = MealTemplate(id=meal_id, user_id=user_id, name=name)
        db.add(meal)
    else:
        meal.name = name
        meal.updated_at = datetime.now(UTC)
    if as_dish is not None:
        meal.as_dish = as_dish
    db.execute(delete(MealTemplateItem).where(MealTemplateItem.meal_id == meal_id))
    db.flush()
    db.add_all(
        MealTemplateItem(meal_id=meal_id, position=i, food_id=food_id, amount=amount)
        for i, (food_id, amount) in enumerate(items)
    )
    db.commit()
    return meal


def set_meal_favorite(db: Session, user_id: int, meal_id: uuid.UUID, favorite: bool) -> bool:
    """Idempotentne, jak `set_favorite`. False, gdy konto nie ma (już) takiego posiłku."""
    meal = db.get(MealTemplate, meal_id)
    if meal is None or meal.user_id != user_id:
        return False
    if favorite and meal.favorite_at is None:
        meal.favorite_at = datetime.now(UTC)
    elif not favorite:
        meal.favorite_at = None
    db.commit()
    return True


def delete_meal(db: Session, user_id: int, meal_id: uuid.UUID) -> bool:
    """Brak posiłku to sukces (powtórka z kolejki); False: posiłek innego konta."""
    meal = db.get(MealTemplate, meal_id)
    if meal is None:
        return True
    if meal.user_id != user_id:
        return False
    db.execute(delete(MealTemplateItem).where(MealTemplateItem.meal_id == meal_id))
    db.delete(meal)
    db.commit()
    return True


# ---------- AI ----------


def log_ai_run(
    db: Session,
    user_id: int,
    task: str,
    provider: str,
    model: str,
    status: str,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
) -> AiRun:
    """Zapisuje wywołanie modelu konta z kosztem według cennika (`core/ai_cost.py`)."""
    run = AiRun(
        user_id=user_id,
        task=task,
        provider=provider,
        model=model,
        status=status,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=call_cost(model, input_tokens, output_tokens),
    )
    db.add(run)
    db.commit()
    return run


def reject_ai_run(db: Session, user_id: int, run_id: int) -> None:
    """Odpowiedź modelu odrzucona przez kod: zostaje w kosztach, ale nie zabiera limitu."""
    run = db.get(AiRun, run_id)
    if run is not None and run.user_id == user_id:
        run.status = "invalid"
        db.commit()


def user_tier(db: Session, user_id: int) -> str | None:
    return db.scalar(select(AppUser.tier).where(AppUser.id == user_id))


def count_ok_ai_runs(
    db: Session, user_id: int, tasks: list[str], start: datetime, end: datetime
) -> int:
    """Udane wywołania z podanych zadań: tyle z limitu planu konto już wykorzystało."""
    return db.scalar(
        select(func.count())
        .select_from(AiRun)
        .where(
            AiRun.user_id == user_id,
            AiRun.created_at >= start,
            AiRun.created_at < end,
            AiRun.status == "ok",
            AiRun.task.in_(tasks),
        )
    )


def ai_runs_between(db: Session, user_id: int, start: datetime, end: datetime) -> list[AiRun]:
    return list(
        db.scalars(
            select(AiRun).where(
                AiRun.user_id == user_id, AiRun.created_at >= start, AiRun.created_at < end
            )
        )
    )


# ---------- dziennik ----------


def save_meal_entry(
    db: Session, user_id: int, entry: MealEntry | None, entry_id: uuid.UUID, **fields
) -> MealEntry:
    """Tworzy wpis konta albo nadpisuje pola istniejącego (`entry` należy już do konta)."""
    if entry is None:
        entry = MealEntry(id=entry_id, user_id=user_id, **fields)
        db.add(entry)
    else:
        for name, value in fields.items():
            setattr(entry, name, value)
    db.commit()
    db.refresh(entry)
    return entry


def delete_meal_entry(db: Session, user_id: int, entry_id: uuid.UUID) -> bool:
    """Brak wpisu to sukces (powtórka z kolejki); False: wpis innego konta, zostaje."""
    entry = db.get(MealEntry, entry_id)
    if entry is None:
        return True
    if entry.user_id != user_id:
        return False
    db.delete(entry)
    db.commit()
    return True


def supplement_doses(db: Session, user_id: int) -> dict[uuid.UUID, dict[str, float]]:
    """Skład dawki suplementów konta (także usuniętych z listy): {suplement: {składnik: ilość}}."""
    query = (
        select(SupplementNutrient)
        .join(Supplement, Supplement.id == SupplementNutrient.supplement_id)
        .where(Supplement.user_id == user_id)
    )
    doses: dict[uuid.UUID, dict[str, float]] = {}
    for row in db.scalars(query):
        doses.setdefault(row.supplement_id, {})[row.nutrient_id] = row.amount
    return doses


def supplement_intakes_between(
    db: Session, user_id: int, start: date, end: date
) -> list[uuid.UUID]:
    """Suplement konta przy każdym odhaczeniu w okresie (także usuniętych z listy: historia)."""
    return list(
        db.scalars(
            select(SupplementIntake.supplement_id)
            .join(Supplement, Supplement.id == SupplementIntake.supplement_id)
            .where(
                Supplement.user_id == user_id,
                SupplementIntake.date >= start,
                SupplementIntake.date <= end,
            )
        )
    )


def meal_entries_by_ids(db: Session, user_id: int, ids: list[uuid.UUID]) -> list[MealEntry]:
    """Wpisy konta o podanych identyfikatorach. Cudze są pomijane, jak nieistniejące."""
    if not ids:
        return []
    return list(
        db.scalars(select(MealEntry).where(MealEntry.user_id == user_id, MealEntry.id.in_(ids)))
    )


def meal_entries_for_day(db: Session, user_id: int, day: date) -> list[MealEntry]:
    return list(
        db.scalars(
            select(MealEntry)
            .where(MealEntry.user_id == user_id, MealEntry.date == day)
            .order_by(MealEntry.created_at)
        )
    )
