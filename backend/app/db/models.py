"""Model danych (dokumentacja, rozdział 8).

Zasady:
- osiem wartości z etykiety UE to kolumny w `food`; mikroskładniki są w `food_nutrient`,
- `meal_entry` przechowuje wartości zamrożone w chwili zapisu (historia nie zmienia się wstecz),
- `health_sample` ma klucz naturalny (user_id, type, starts_at, source), więc import jest
  idempotentny,
- dane użytkownika należą do konta (`user_id`, etap 8, kroki 2 i 3). Dziennik treningu, TM,
  przełożenia i analizy wideo należą do konta przez swój plan, składniki zapisanego posiłku
  przez posiłek, a skład i odhaczenia suplementu przez suplement,
- `food` jest wspólnym katalogiem (`owner_id` puste) z prywatnymi produktami kont.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
    false,
    func,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

JsonType = JSON().with_variant(JSONB(), "postgresql")


class UtcDateTime(TypeDecorator):
    """Znacznik czasu zawsze w UTC i zawsze ze strefą.

    Postgres przechowuje `timestamptz`. SQLite (testy, szybki start bez Dockera) gubi
    strefę, więc przy odczycie jest ona dopisywana. Daty bez strefy są odrzucane, żeby
    czas lokalny nie trafił do bazy przez pomyłkę.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Data bez strefy czasowej: najpierw ustal strefę.")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


TZDateTime = UtcDateTime()


def utcnow() -> datetime:
    """Bieżący czas dla znaczników nadawanych przez aplikację.

    Znaczniki czasu wpisuje aplikacja, a nie baza: wartość domyślna `now()` z migracji
    działa tylko na Postgresie, SQLite nie zna tej funkcji i zapis kończył się błędem.
    """
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class MacroColumns:
    """Wartości z etykiety UE. W `food` na 100 g, w `meal_entry` dla zapisanej porcji."""

    kcal: Mapped[float | None]
    protein_g: Mapped[float | None]
    fat_g: Mapped[float | None]
    sat_fat_g: Mapped[float | None]
    carbs_g: Mapped[float | None]
    sugars_g: Mapped[float | None]
    fiber_g: Mapped[float | None]
    salt_g: Mapped[float | None]


# ---------- Dieta ----------


class Nutrient(Base):
    """Słownik mikroskładników (seed/nutrients.json)."""

    __tablename__ = "nutrient"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name_pl: Mapped[str] = mapped_column(String(64))
    unit: Mapped[str] = mapped_column(String(8))
    grp: Mapped[str] = mapped_column(String(16))  # vitamin | mineral
    rda: Mapped[float | None]


class Food(MacroColumns, Base):
    """Produkt: wspólny (`owner_id` puste) albo prywatny jednego konta (etap 8, krok 3).

    Wspólne są produkty z OFF i USDA, każdy produkt z kodem kreskowym oraz wbudowana woda
    i napoje z kofeiną. Prywatne są własne produkty bez kodu i szacunki AI.
    """

    __tablename__ = "food"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(16))  # packaged | generic | recipe
    barcode: Mapped[str | None] = mapped_column(String(14), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    name_en: Mapped[str | None] = mapped_column(String(255))
    brand: Mapped[str | None] = mapped_column(String(255))
    category: Mapped[str | None] = mapped_column(String(64))
    serving_g: Mapped[float | None]
    # Jednostka odniesienia: wartości są na 100 g albo (napoje) na 100 ml.
    unit: Mapped[str] = mapped_column(String(2), default="g", server_default="g")
    origin: Mapped[str] = mapped_column(String(16))  # off | fdc | user | ai_label | ai
    # Skąd pochodzą aktualne wartości: label | reference | estimated | user
    macro_source: Mapped[str] = mapped_column(String(16))
    # Kiedy dane ostatnio zmieniono w źródle (np. w Open Food Facts).
    source_updated_at: Mapped[datetime | None] = mapped_column(TZDateTime)
    # Kiedy użytkownik potwierdził zgodność z etykietą. NULL = niezweryfikowany.
    verified_at: Mapped[datetime | None] = mapped_column(TZDateTime)
    generic_parent_id: Mapped[int | None] = mapped_column(ForeignKey("food.id"))
    fetched_at: Mapped[datetime | None] = mapped_column(TZDateTime)
    raw: Mapped[dict | None] = mapped_column(JsonType)
    # Produkt bez kodu kreskowego: identyfikator nadany na telefonie (idempotentny zapis).
    client_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, unique=True)
    # Rekord USDA FoodData Central, z którego pochodzą mikroskładniki (etap 6).
    fdc_id: Mapped[int | None]
    fdc_description: Mapped[str | None] = mapped_column(String(255))
    # Kiedy produkt był sprawdzany w tabeli USDA (automatycznie albo ręcznie). Produkt bez
    # pewnego dopasowania nie jest wyszukiwany ponownie przy każdym wpisie.
    fdc_checked_at: Mapped[datetime | None] = mapped_column(TZDateTime)


class UserFoodFavorite(Base):
    """Ulubiony produkt konta. Wiersz jest = ulubiony; osobno od produktu, bo ten bywa wspólny."""

    __tablename__ = "user_food_favorite"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    food_id: Mapped[int] = mapped_column(
        ForeignKey("food.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(TZDateTime, default=utcnow)


class FoodAlias(Base):
    __tablename__ = "food_alias"

    food_id: Mapped[int] = mapped_column(
        ForeignKey("food.id", ondelete="CASCADE"), primary_key=True
    )
    alias: Mapped[str] = mapped_column(String(255), primary_key=True)


class FoodNutrient(Base):
    __tablename__ = "food_nutrient"

    food_id: Mapped[int] = mapped_column(
        ForeignKey("food.id", ondelete="CASCADE"), primary_key=True
    )
    nutrient_id: Mapped[str] = mapped_column(ForeignKey("nutrient.id"), primary_key=True)
    amount_per_100g: Mapped[float]
    source: Mapped[str] = mapped_column(String(16))  # label | reference | estimated


class MealEntry(MacroColumns, Base):
    __tablename__ = "meal_entry"
    __table_args__ = (Index("ix_meal_entry_user_date", "user_id", "date"),)

    # UUID nadaje telefon: powtórzona wysyłka z kolejki offline nie tworzy duplikatu.
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"))
    date: Mapped[date] = mapped_column(Date)
    meal_slot: Mapped[str] = mapped_column(String(16))
    # Usunięcie produktu nie usuwa wpisu: nazwa i wartości są we wpisie.
    food_id: Mapped[int | None] = mapped_column(ForeignKey("food.id", ondelete="SET NULL"))
    food_name: Mapped[str] = mapped_column(String(255))
    # Ilość w gramach albo mililitrach (`unit`), skopiowana z produktu w chwili dodania.
    amount: Mapped[float]
    unit: Mapped[str] = mapped_column(String(2), default="g", server_default="g")
    micros: Mapped[dict | None] = mapped_column(JsonType)
    # Skąd są wartości porcji: źródło produktu (label | user | reference) albo `estimated`,
    # gdy składnika ze zdjęcia lub opisu nie było w bazie i liczy się szacunek modelu.
    macro_source: Mapped[str | None] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(16))  # scan | search | photo | text | manual | meal
    # Usunięcie wywołania (np. razem z kontem) nie usuwa wpisu, tylko zdejmuje powiązanie.
    ai_run_id: Mapped[int | None] = mapped_column(ForeignKey("ai_run.id", ondelete="SET NULL"))
    # Wpisy z tym samym `dish_id` to w Diecie jedna pozycja o nazwie `dish_name` (30.11.2026).
    # Wartości zostają we wpisach, więc sumy, witaminy i historia liczą się jak dotąd.
    dish_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    dish_name: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=utcnow, server_default=func.now()
    )


class DailyTarget(Base):
    """Cel dzienny obowiązujący od `date_from` do następnej zmiany celów.

    Zmiana celów zapisuje komplet wierszy z nową datą, więc dni sprzed zmiany
    zachowują stare cele. Wiersz z pustymi `min` i `max` oznacza „bez celu".
    """

    __tablename__ = "daily_target"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    date_from: Mapped[date] = mapped_column(Date, primary_key=True)
    # Identyfikator mikroskładnika albo nazwa kolumny makro (np. "kcal", "protein_g").
    nutrient_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    min: Mapped[float | None]
    max: Mapped[float | None]


class UserProfile(Base):
    """Dane do szacowania zapotrzebowania: jeden wiersz na konto."""

    __tablename__ = "user_profile"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    sex: Mapped[str] = mapped_column(String(8))  # male | female
    birth_date: Mapped[date] = mapped_column(Date)
    height_cm: Mapped[float]
    weight_kg: Mapped[float]
    lifestyle: Mapped[str] = mapped_column(String(16))  # klucz z core.profile.LIFESTYLES
    steps_per_day: Mapped[int]  # średnia; w etapie 3 z Apple Zdrowie
    strength_sessions_week: Mapped[int]
    strength_minutes: Mapped[int]  # długość jednej sesji
    cardio_minutes_week: Mapped[int]
    goal: Mapped[str] = mapped_column(String(8))  # lose | maintain | gain
    pace_kg_week: Mapped[float]
    protein_g_per_kg: Mapped[float | None]  # None = domyślne dla celu
    # Masa ciała z trendu pomiarów i kroki z Apple Zdrowie zamiast wpisanych (02.12.2026).
    # Wpisane wartości zostają zapasem, gdy pomiarów jest za mało.
    use_measurements: Mapped[bool] = mapped_column(default=True, server_default=true())
    updated_at: Mapped[datetime] = mapped_column(TZDateTime, default=utcnow, onupdate=utcnow)


class Supplement(Base):
    """Suplement z listy użytkownika (23.11.2026). Usunięty zostaje w historii (`archived_at`)."""

    __tablename__ = "supplement"

    # UUID nadaje telefon: dodanie suplementu może czekać w kolejce offline.
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    dose: Mapped[str | None] = mapped_column(String(40))  # np. „2000 IU", „5 g", „1 kapsułka"
    # Etykieta podaje skład na `serving_amount`, a bierzesz `taken_amount` (30.11.2026).
    # Obie puste: skład jest od razu na jedną dawkę.
    serving_amount: Mapped[float | None]
    taken_amount: Mapped[float | None]
    amount_unit: Mapped[str | None] = mapped_column(String(16))
    # Składniki spoza słownika (kolagen, MSM): [{name, amount, unit}], ilości z etykiety.
    extras: Mapped[list | None] = mapped_column(JsonType)
    # Jednorazowy: jest na liście tylko tego dnia. NULL = stały.
    only_on: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(TZDateTime, default=utcnow)
    archived_at: Mapped[datetime | None] = mapped_column(TZDateTime)


class SupplementNutrient(Base):
    """Składnik jednej dawki suplementu (24.11.2026), w jednostce słownika (mg albo µg)."""

    __tablename__ = "supplement_nutrient"

    supplement_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("supplement.id", ondelete="CASCADE"), primary_key=True
    )
    nutrient_id: Mapped[str] = mapped_column(ForeignKey("nutrient.id"), primary_key=True)
    amount: Mapped[float]  # w dawce, którą bierzesz
    label_amount: Mapped[float | None]  # na porcję z etykiety; NULL = to samo co `amount`


class SupplementIntake(Base):
    """Suplement wzięty danego dnia. Wiersz jest = wzięty; klucz naturalny (dzień, suplement)."""

    __tablename__ = "supplement_intake"

    date: Mapped[date] = mapped_column(Date, primary_key=True)
    supplement_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("supplement.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(TZDateTime, default=utcnow)


class MealTemplate(Base):
    """Zapisany posiłek: zestaw produktów z ilościami, dodawany do dnia jednym stuknięciem.

    Zestaw przechowuje produkty i ilości, nie wartości. Wartości liczy wpis dziennika
    w chwili dodania (i tam są zamrażane), więc poprawka produktu działa w przód.
    """

    __tablename__ = "meal_template"

    # UUID nadaje telefon: zapis zestawu może czekać w kolejce offline.
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    # Danie: w Diecie jedna pozycja zamiast osobnych produktów (30.11.2026).
    as_dish: Mapped[bool] = mapped_column(default=False, server_default=false())
    favorite_at: Mapped[datetime | None] = mapped_column(TZDateTime)
    created_at: Mapped[datetime] = mapped_column(TZDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(TZDateTime, default=utcnow, onupdate=utcnow)


class MealTemplateItem(Base):
    __tablename__ = "meal_template_item"

    meal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("meal_template.id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(primary_key=True)
    # CASCADE: przy usuwaniu konta jego prywatny produkt może zniknąć przed posiłkiem.
    food_id: Mapped[int] = mapped_column(ForeignKey("food.id", ondelete="CASCADE"))
    amount: Mapped[float]  # g albo ml, jak w produkcie


# ---------- Trening ----------


class Plan(Base):
    """Plan treningowy. Od etapu 7 (14.12.2026) może być ich kilka, a jeden jest aktywny.

    `mode`: `powerlifting` (test, zawody, TM, podejścia) albo `general` (bez zawodów i TM).
    `source`: skąd plan pochodzi (`import` z pliku, `preset` z gotowców, `ai`, `manual`).
    Zarchiwizowany plan (`archived_at`) nie jest na liście, ale jego dziennik zostaje.
    Każde konto ma swoje plany i swój aktywny plan.
    """

    __tablename__ = "plan"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(128))
    data: Mapped[dict] = mapped_column(JsonType)  # zawartość pliku planu (np. plan_amp_2027.json)
    mode: Mapped[str] = mapped_column(String(16), default="powerlifting")
    source: Mapped[str] = mapped_column(String(16), default="import")
    is_active: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(TZDateTime, default=utcnow)
    archived_at: Mapped[datetime | None] = mapped_column(TZDateTime)


class PlanSettings(Base):
    __tablename__ = "plan_settings"

    plan_id: Mapped[int] = mapped_column(
        ForeignKey("plan.id", ondelete="CASCADE"), primary_key=True
    )
    tm: Mapped[dict] = mapped_column(JsonType, default=dict)  # {"<faza>": {"S":..,"B":..,"D":..}}
    meet_date: Mapped[date | None] = mapped_column(Date)
    adj: Mapped[dict] = mapped_column(JsonType, default=dict)  # {"ins": [...], "rem": [...]}
    collars: Mapped[bool] = mapped_column(default=False)
    # Największy talerz na siłowni (25.11.2026): bez 25 kg talerze liczą się od 20 kg.
    plates_25: Mapped[bool] = mapped_column(default=True, server_default=true())


class SessionLog(Base):
    __tablename__ = "session_log"

    plan_id: Mapped[int] = mapped_column(
        ForeignKey("plan.id", ondelete="CASCADE"), primary_key=True
    )
    session_key: Mapped[str] = mapped_column(String(16), primary_key=True)  # np. "t03-D2"
    gym: Mapped[str | None] = mapped_column(String(64))
    bodyweight: Mapped[float | None]
    note: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=utcnow, server_default=func.now(), onupdate=utcnow
    )


class SessionMove(Base):
    """Przełożony trening (08.12.2026): sesja planu w innym dniu niż w kalendarzu.

    Zapisana jest tylko decyzja użytkownika; kolejne sesje, które wypadłyby tego samego
    dnia albo wcześniej, przesuwa `core/season.py` (`apply_moves`) przy budowie kalendarza.
    """

    __tablename__ = "session_move"

    plan_id: Mapped[int] = mapped_column(
        ForeignKey("plan.id", ondelete="CASCADE"), primary_key=True
    )
    session_key: Mapped[str] = mapped_column(String(16), primary_key=True)
    date: Mapped[date] = mapped_column(Date)
    updated_at: Mapped[datetime] = mapped_column(TZDateTime, default=utcnow, onupdate=utcnow)


class TechniqueResult(Base):
    """Zapisana analiza wideo przy ćwiczeniu sesji (09.12.2026): same liczby i miniatury.

    Wideo nie opuszcza telefonu; `reps` to wynik `core/technique.py` dla każdego powtórzenia,
    `thumbs` to małe JPEG-i z dołu powtórzeń (adresy danych, po kilka kB).
    """

    __tablename__ = "technique_result"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)  # nadany na telefonie
    plan_id: Mapped[int] = mapped_column(ForeignKey("plan.id", ondelete="CASCADE"), index=True)
    session_key: Mapped[str] = mapped_column(String(16))
    ex_index: Mapped[int]
    lift: Mapped[str] = mapped_column(String(8))  # squat | bench | deadlift
    analyzed_at: Mapped[datetime] = mapped_column(TZDateTime)
    summary: Mapped[str] = mapped_column(Text)
    reps: Mapped[list] = mapped_column(JsonType)
    thumbs: Mapped[dict] = mapped_column(JsonType)  # {"1": "data:image/jpeg;base64,…"}
    frames_total: Mapped[int]
    frames_used: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(TZDateTime, default=utcnow)


class SetLog(Base):
    __tablename__ = "set_log"

    plan_id: Mapped[int] = mapped_column(
        ForeignKey("plan.id", ondelete="CASCADE"), primary_key=True
    )
    session_key: Mapped[str] = mapped_column(String(16), primary_key=True)
    ex_index: Mapped[int] = mapped_column(primary_key=True)
    kg: Mapped[float | None]
    reps: Mapped[float | None]
    rpe: Mapped[float | None]
    done: Mapped[bool] = mapped_column(default=False)
    ok: Mapped[str | None] = mapped_column(String(1))  # podejścia: "y" | "n"


# ---------- Zdrowie ----------


class HealthSample(Base):
    """Surowe próbki z Apple Health (wysyła je automatyzacja Skrótów)."""

    __tablename__ = "health_sample"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    type: Mapped[str] = mapped_column(String(24), primary_key=True)
    starts_at: Mapped[datetime] = mapped_column(TZDateTime, primary_key=True)
    source: Mapped[str] = mapped_column(String(64), primary_key=True)
    ends_at: Mapped[datetime | None] = mapped_column(TZDateTime)
    value: Mapped[float | None]
    label: Mapped[str | None] = mapped_column(String(32))  # np. faza snu
    unit: Mapped[str | None] = mapped_column(String(16))
    received_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=utcnow, server_default=func.now()
    )


class CaffeineDose(Base):
    """Kofeina poza dziennikiem, np. tabletka przed treningiem (08.12.2026).

    Kofeina z napojów i jedzenia jest w `meal_entry.micros`; tu tylko dawki wpisane w mg.
    UUID nadaje telefon, więc powtórka z kolejki offline nie dubluje dawki.
    """

    __tablename__ = "caffeine_dose"
    __table_args__ = (Index("ix_caffeine_dose_user_date", "user_id", "date"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"))
    date: Mapped[date] = mapped_column(Date)  # dzień według zegara telefonu
    taken_at: Mapped[datetime] = mapped_column(TZDateTime)  # godzina wzięcia, nie zapisu
    mg: Mapped[float]
    name: Mapped[str] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(TZDateTime, default=utcnow)


class BodyWeight(Base):
    """Poranna waga wpisana ręcznie. Ma pierwszeństwo przed Apple Zdrowie."""

    __tablename__ = "body_weight"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    kg: Mapped[float]
    updated_at: Mapped[datetime] = mapped_column(TZDateTime, default=utcnow, onupdate=utcnow)


class MeetWeek(Base):
    """Szablon tygodnia startowego. Wartości wpisuje użytkownik. Jeden wiersz na konto."""

    __tablename__ = "meet_week"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    threshold_percent: Mapped[float]
    days: Mapped[list] = mapped_column(JsonType)  # [{days_before, target_kg, food, …}]
    updated_at: Mapped[datetime] = mapped_column(TZDateTime, default=utcnow, onupdate=utcnow)


class MeetWeekCheck(Base):
    """Odhaczona pozycja tygodnia startowego. Wiersz jest = zrobione."""

    __tablename__ = "meet_week_check"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date] = mapped_column(Date, primary_key=True)
    field: Mapped[str] = mapped_column(String(16), primary_key=True)


# ---------- AI ----------


class AiRun(Base):
    """Każde wywołanie modelu z kontem, które je zleciło: podstawa licznika kosztów."""

    __tablename__ = "ai_run"
    __table_args__ = (Index("ix_ai_run_user_created", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"))
    task: Mapped[str] = mapped_column(String(32))
    provider: Mapped[str] = mapped_column(String(16))
    model: Mapped[str] = mapped_column(String(64))
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]
    cost_usd: Mapped[float | None]
    status: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(
        TZDateTime, default=utcnow, server_default=func.now()
    )


class CoachSettings(Base):
    """Ustawienia Coacha: jeden wiersz na konto."""

    __tablename__ = "coach_settings"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    # Zgoda na wysyłanie danych zdrowotnych (masa ciała) do modelu.
    share_health: Mapped[bool] = mapped_column(default=False)


class TrainingSettings(Base):
    """Ustawienia treningu użytkownika (nie planu, więc zostają po przełączeniu planu)."""

    __tablename__ = "training_settings"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    # Różne siłownie: przycisk „Siłownia” w sesji i „Ostatnio” najpierw z tej samej siłowni.
    track_gym: Mapped[bool] = mapped_column(default=False)


class CoachNote(Base):
    """Komentarz Coacha: jeden na konto, dzień i zakres, kolejny zastępuje poprzedni."""

    __tablename__ = "coach_note"
    __table_args__ = (
        Index("ux_coach_note_user_date_scope", "user_id", "date", "scope", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"))
    date: Mapped[date] = mapped_column(Date, index=True)
    scope: Mapped[str] = mapped_column(String(8))  # day | week
    text: Mapped[str] = mapped_column(Text)  # najważniejszy wniosek
    body: Mapped[dict | None] = mapped_column(JsonType)  # observations, next_steps
    facts: Mapped[list | None] = mapped_column(JsonType)  # fakty, które dostał model
    created_at: Mapped[datetime | None] = mapped_column(TZDateTime, default=utcnow)
    ai_run_id: Mapped[int | None] = mapped_column(ForeignKey("ai_run.id"))


class AppUser(Base):
    """Konto (etap 8). Konto #1 to dotychczasowy właściciel (`ensure_owner_user`)."""

    __tablename__ = "app_user"
    # Import znajduje konto po hashu tokenu; konta bez tokenu (NULL) nie kolidują.
    __table_args__ = (Index("ux_app_user_ingest_token_hash", "ingest_token_hash", unique=True),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)  # małe litery
    name: Mapped[str | None] = mapped_column(String(60))  # imię i nazwisko, opcjonalne
    password_hash: Mapped[str] = mapped_column(Text, default="")  # scrypt$… z app.security
    tier: Mapped[str] = mapped_column(String(16), default="free")  # free | pro
    is_admin: Mapped[bool] = mapped_column(default=False)
    ingest_token_hash: Mapped[str | None] = mapped_column(String(128))  # SHA-256 tokenu Skrótów
    created_at: Mapped[datetime] = mapped_column(TZDateTime, default=utcnow)
    disabled_at: Mapped[datetime | None] = mapped_column(TZDateTime)


class InviteCode(Base):
    """Jednorazowy kod zaproszenia; plan (`tier`) przechodzi na zakładane konto."""

    __tablename__ = "invite_code"

    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    tier: Mapped[str] = mapped_column(String(16), default="free")
    note: Mapped[str | None] = mapped_column(String(120))  # dla admina, np. imię znajomego
    created_by: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    created_at: Mapped[datetime] = mapped_column(TZDateTime, default=utcnow)
    expires_at: Mapped[datetime | None] = mapped_column(TZDateTime)
    # Kod usuniętego konta zostaje użyty: rozstrzyga `used_at`, nie `used_by`.
    used_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id", ondelete="SET NULL"))
    used_at: Mapped[datetime | None] = mapped_column(TZDateTime)
