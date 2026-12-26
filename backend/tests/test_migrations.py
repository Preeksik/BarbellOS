"""Baza zbudowana migracjami (nie przez create_all) musi przyjmować zapisy.

Pozostałe testy tworzą tabele wprost z modeli, więc nie widzą różnic między modelami
a migracjami. Ten test przechodzi tę samą drogę co prawdziwa instalacja na SQLite:
`alembic upgrade head`, a potem zapisy przez API.
"""

import datetime as dt
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.core.caffeine import BUILTIN_DRINKS
from app.core.fluids import WATER_CLIENT_ID
from app.db.models import Base, Food
from app.db.session import get_db
from app.main import create_app
from tests.conftest import INGEST_TOKEN, PASSWORD

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture
def migrated(tmp_path, settings):
    url = f"sqlite:///{tmp_path / 'migrated.db'}"
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "app" / "db" / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logging"] = False
    command.upgrade(config, "head")

    engine = create_engine(url, connect_args={"check_same_thread": False})
    factory = sessionmaker(engine, expire_on_commit=False)

    def override_db():
        with factory() as db:
            yield db

    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = override_db
    with TestClient(app, base_url="https://testserver") as client:
        assert client.post("/api/auth/login", json={"password": PASSWORD}).status_code == 200
        yield client, factory, engine
    engine.dispose()


def test_migrations_create_every_table_and_column_from_models(migrated):
    _, _, engine = migrated
    inspector = inspect(engine)
    for table in Base.metadata.sorted_tables:
        in_database = {column["name"] for column in inspector.get_columns(table.name)}
        assert in_database == {column.name for column in table.columns}, table.name


def test_writes_work_on_a_migrated_sqlite_database(migrated):
    client, factory, _ = migrated

    ingest = client.post(
        "/api/health/ingest",
        headers={"Authorization": f"Bearer {INGEST_TOKEN}"},
        json={"type": "weight", "starts": ["2026-11-16T07:00:00+01:00"], "values": [75.2]},
    )
    assert ingest.status_code == 200
    assert ingest.json()["inserted"] == 1

    with factory() as db:
        food = Food(
            kind="packaged", name="Napój", origin="user", macro_source="user", unit="ml", kcal=21
        )
        db.add(food)
        db.commit()
        food_id = food.id
    entry = client.put(
        f"/api/diary/entries/{uuid.uuid4()}",
        json={"date": "2026-11-16", "meal_slot": "snack", "food_id": food_id, "amount": 330},
    )
    assert entry.status_code == 200
    assert entry.json()["unit"] == "ml"
    assert entry.json()["created_at"] is not None
    assert client.get("/api/diary/2026-11-16").json()["totals"]["kcal"] == pytest.approx(69.3)


def test_old_activity_is_converted_to_lifestyle_and_training(tmp_path):
    """Migracja 0006: profil zapisany ze starym polem `activity` dostaje nowe pola."""
    from sqlalchemy import text

    url = f"sqlite:///{tmp_path / 'old_profile.db'}"
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "app" / "db" / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logging"] = False
    command.upgrade(config, "0005")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO user_profile (id, sex, birth_date, height_cm, weight_kg, activity, "
                "goal, pace_kg_week, updated_at) VALUES (1, 'male', '1998-05-10', 180, 80, "
                "'very_active', 'lose', 0.5, '2026-11-17 10:00:00')"
            )
        )
    command.upgrade(config, "head")
    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT lifestyle, steps_per_day, strength_sessions_week, strength_minutes, "
                "cardio_minutes_week FROM user_profile"
            )
        ).one()
    engine.dispose()
    assert tuple(row) == ("physical", 5000, 6, 60, 0)


def check_old_ai_entries_become_products(url: str, prepare=None) -> None:
    """Migracja 0011: dawne wpisy z AI bez produktu dostają produkt (22.11.2026).

    Wspólne dla SQLite (tutaj) i Postgresa (`test_postgres.py`, w CI). `prepare` czyści bazę.
    """
    import datetime as dt

    import sqlalchemy as sa

    engine = create_engine(url)
    if prepare:
        prepare(engine)
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "app" / "db" / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logging"] = False
    command.upgrade(config, "0010")

    entry = sa.table(
        "meal_entry",
        *(sa.column(c, t) for c, t in (
            ("id", sa.Uuid), ("date", sa.Date), ("meal_slot", sa.String), ("food_name", sa.String),
            ("amount", sa.Float), ("unit", sa.String), ("micros", sa.JSON),
            ("macro_source", sa.String), ("source", sa.String),
            ("created_at", sa.DateTime(timezone=True)), ("kcal", sa.Float),
            ("protein_g", sa.Float), ("carbs_g", sa.Float),
        )),
    )  # fmt: skip
    nutrient = sa.table(
        "nutrient", *(sa.column(c, sa.String) for c in ("id", "name_pl", "unit", "grp"))
    )
    micros = {"vit_c": {"amount": 6.0, "source": "estimated"}}
    rows = [
        ("Pączek z polewą", 80, 300, 4, 40, dt.datetime(2026, 11, 20, 8, tzinfo=dt.UTC)),
        # Ten sam produkt później: produkt bierze wartości z najnowszego wpisu.
        ("pączek  Z POLEWĄ", 100, 400, 5, 50, dt.datetime(2026, 11, 21, 8, tzinfo=dt.UTC)),
        ("Spaghetti z leczo", 400, 600, 24, 80, dt.datetime(2026, 11, 21, 13, tzinfo=dt.UTC)),
    ]
    with engine.begin() as conn:
        conn.execute(nutrient.insert().values(id="vit_c", name_pl="C", unit="mg", grp="vitamin"))
        conn.execute(
            entry.insert(),
            [
                {"id": uuid.uuid4(), "date": dt.date(2026, 11, 20), "meal_slot": "lunch",
                 "food_name": name, "amount": amount, "unit": "g", "micros": micros,
                 "macro_source": "estimated", "source": "photo", "created_at": at,
                 "kcal": kcal, "protein_g": protein, "carbs_g": carbs}
                for name, amount, kcal, protein, carbs, at in rows
            ],
        )  # fmt: skip

    command.upgrade(config, "head")

    with engine.connect() as conn:
        orphans = conn.execute(text("SELECT count(*) FROM meal_entry WHERE food_id IS NULL"))
        assert orphans.scalar() == 0
        foods = conn.execute(
            text("SELECT id, name, kcal, protein_g, fat_g, carbs_g, origin, macro_source"
                 " FROM food ORDER BY id")
        ).all()  # fmt: skip
        assert [(f.name, f.kcal, f.protein_g, f.fat_g, f.carbs_g) for f in foods] == [
            ("pączek  Z POLEWĄ", 400, 5, None, 50),  # 100 g = wartości na 100 g; brak = NULL
            ("Spaghetti z leczo", 150, 6, None, 20),  # 600 kcal w 400 g
        ]
        assert {(f.origin, f.macro_source) for f in foods} == {("ai", "estimated")}
        linked = conn.execute(
            text("SELECT food_id, count(*) FROM meal_entry GROUP BY food_id ORDER BY food_id")
        ).all()
        assert [n for _, n in linked] == [2, 1]  # oba pączki wskazują jeden produkt
        vit_c = conn.execute(
            text("SELECT amount_per_100g, source FROM food_nutrient WHERE food_id = :id"),
            {"id": foods[1].id},
        ).one()
        assert vit_c.amount_per_100g == pytest.approx(1.5) and vit_c.source == "estimated"
    engine.dispose()


def test_old_ai_entries_become_products(tmp_path):
    check_old_ai_entries_become_products(f"sqlite:///{tmp_path / 'old.db'}")


def check_existing_plan_becomes_active(url: str, prepare=None) -> None:
    """Migracja 0024: dotychczasowy plan (AMP 2027) staje się aktywnym planem trójbojowym
    z importu, z datą utworzenia ze strefą; jego dziennik zostaje (etap 7, 14.12.2026).

    Wspólne dla SQLite (tutaj) i Postgresa (`test_postgres.py`, w CI). `prepare` czyści bazę.
    """
    import datetime as dt

    import sqlalchemy as sa

    engine = create_engine(url)
    if prepare:
        prepare(engine)
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "app" / "db" / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logging"] = False
    command.upgrade(config, "0023")

    plan = sa.table("plan", sa.column("id"), sa.column("name"), sa.column("data", sa.JSON))
    set_log = sa.table(
        "set_log",
        *(sa.column(c) for c in ("plan_id", "session_key", "ex_index", "kg")),
        sa.column("done", sa.Boolean),
    )
    with engine.begin() as conn:
        conn.execute(plan.insert().values(id=1, name="AMP 2027", data={"meta": {}}))
        conn.execute(
            set_log.insert().values(
                plan_id=1,
                session_key="t01-D1",
                ex_index=0,
                kg=150,
                done=True,
            )
        )
    before = dt.datetime.now(dt.UTC) - dt.timedelta(minutes=1)
    command.upgrade(config, "head")

    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT mode, source, is_active, created_at, archived_at FROM plan")
        ).one()
        assert (row.mode, row.source, bool(row.is_active)) == ("powerlifting", "import", True)
        assert row.archived_at is None
        created = row.created_at
        if isinstance(created, str):  # SQLite zwraca tekst
            created = dt.datetime.fromisoformat(created)
        if created.tzinfo is None:  # SQLite gubi strefę; zapisana wartość jest w UTC
            created = created.replace(tzinfo=dt.UTC)
        assert created >= before
        assert conn.execute(text("SELECT count(*) FROM set_log WHERE plan_id = 1")).scalar() == 1
    engine.dispose()


def test_existing_plan_becomes_active(tmp_path):
    check_existing_plan_becomes_active(f"sqlite:///{tmp_path / 'plan.db'}")


def check_track_gym_from_session_log(
    url: str, gyms: list[str | None], expected: bool, prepare=None
):
    """Migracja 0025: „Różne siłownie” włączone, gdy dziennik ma co najmniej dwie różne
    siłownie po normalizacji (wielkość liter, spacje); puste nazwy się nie liczą.

    Wspólne dla SQLite (tutaj) i Postgresa (`test_postgres.py`, w CI). `prepare` czyści bazę.
    """
    import sqlalchemy as sa

    engine = create_engine(url)
    if prepare:
        prepare(engine)
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "app" / "db" / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logging"] = False
    command.upgrade(config, "0024")

    plan = sa.table(
        "plan",
        *(sa.column(c) for c in ("id", "name", "mode", "source")),
        sa.column("data", sa.JSON),
        sa.column("is_active", sa.Boolean),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    log = sa.table(
        "session_log",
        *(sa.column(c) for c in ("plan_id", "session_key", "gym")),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )
    with engine.begin() as conn:
        conn.execute(
            plan.insert().values(
                id=1,
                name="Plan",
                data={"meta": {}},
                mode="powerlifting",
                source="import",
                is_active=True,
                created_at=dt.datetime.now(dt.UTC),
            )
        )
        for i, gym in enumerate(gyms):
            conn.execute(
                log.insert().values(
                    plan_id=1, session_key=f"t01-D{i}", gym=gym, updated_at=dt.datetime.now(dt.UTC)
                )
            )
    command.upgrade(config, "head")

    with engine.connect() as conn:
        rows = conn.execute(text("SELECT user_id, track_gym FROM training_settings")).all()
        assert [(row.user_id, bool(row.track_gym)) for row in rows] == [(1, expected)]
    engine.dispose()


TRACK_GYM_CASES = [
    (["Siłownia A", "Siłownia B"], True),
    (["Siłownia A", " siłownia  a ", "", None], False),  # ta sama po normalizacji
    ([], False),
]


@pytest.mark.parametrize(("gyms", "expected"), TRACK_GYM_CASES)
def test_track_gym_from_session_log(tmp_path, gyms, expected):
    check_track_gym_from_session_log(f"sqlite:///{tmp_path / 'gyms.db'}", gyms, expected)


def check_accounts_after_migration(url: str, prepare=None) -> None:
    """Migracja 0026: konto #1 zakłada aplikacja z jawnym id 1, a następne konto dostaje
    id 2 (Postgres nie przesuwa licznika przy jawnym id); e-mail jest unikalny.

    Wspólne dla SQLite (tutaj) i Postgresa (`test_postgres.py`, w CI). `prepare` czyści bazę.
    """
    from sqlalchemy.exc import IntegrityError

    from app.accounts import ensure_owner_user
    from app.config import Settings
    from app.db.models import AppUser, InviteCode

    engine = create_engine(url)
    if prepare:
        prepare(engine)
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "app" / "db" / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logging"] = False
    command.upgrade(config, "head")

    settings = Settings(_env_file=None, owner_email="ja@example.com", app_password_hash="h")
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as db:
        assert ensure_owner_user(db, settings).id == 1
        friend = AppUser(email="kolega@example.com", password_hash="h")
        db.add(friend)
        db.commit()
        assert friend.id == 2 and friend.tier == "free" and friend.is_admin is False
        db.add(InviteCode(code="ABCD-EFGH-JKMN", created_by=1, used_by=friend.id))
        db.commit()
        db.add(AppUser(email="kolega@example.com", password_hash="h"))
        with pytest.raises(IntegrityError):
            db.commit()
    command.downgrade(config, "0025")
    assert "app_user" not in inspect(engine).get_table_names()
    engine.dispose()


def test_accounts_after_migration(tmp_path):
    check_accounts_after_migration(f"sqlite:///{tmp_path / 'accounts.db'}")


AT = dt.datetime(2026, 12, 1, 6, 30, tzinfo=dt.UTC)
DOSE_ID = uuid.UUID("6f1f6f0e-5f0a-4c7e-9d6b-0d2f6a1b2c3d")
# Wiersze w tabelach sprzed migracji 0027, po jednym na tabelę (health_sample: dwa typy).
ROWS_BEFORE_0027: dict[str, list[dict]] = {
    "plan": [
        {
            "id": 7,
            "name": "Plan",
            "data": {"meta": {"name": "Plan"}},
            "mode": "powerlifting",
            "source": "import",
            "is_active": True,
            "created_at": AT,
            "archived_at": None,
        }
    ],
    "health_sample": [
        {
            "type": kind,
            "starts_at": AT,
            "source": "Zepp",
            "ends_at": AT + dt.timedelta(hours=1),
            "value": value,
            "label": None,
            "unit": unit,
            "received_at": AT,
        }
        for kind, value, unit in (("steps", 5000.0, "count"), ("weight", 78.4, "kg"))
    ],
    "caffeine_dose": [
        {
            "id": DOSE_ID,
            "date": AT.date(),
            "taken_at": AT,
            "mg": 200.0,
            "name": "Tabletka",
            "created_at": AT,
        }
    ],
    "body_weight": [{"date": AT.date(), "kg": 78.4, "updated_at": AT}],
    "meet_week": [
        {
            "id": 1,
            "threshold_percent": 1.5,
            "days": [{"days_before": 1, "fluids": "mój tekst"}],
            "updated_at": AT,
        }
    ],
    "meet_week_check": [{"date": AT.date(), "field": "fluids"}],
    "ai_run": [
        {
            "id": 5,
            "task": "week_review",
            "provider": "gemini",
            "model": "m",
            "input_tokens": 10,
            "output_tokens": 2,
            "cost_usd": 0.01,
            "status": "ok",
            "created_at": AT,
        }
    ],
    "coach_settings": [{"id": 1, "share_health": True}],
    "coach_note": [
        {
            "id": 3,
            "date": AT.date(),
            "scope": "week",
            "text": "Wniosek",
            "body": {"observations": [], "next_steps": []},
            "facts": ["fakt"],
            "created_at": AT,
            "ai_run_id": 5,
        }
    ],
}


def _table(bind, name: str):
    """Tabela z kolumnami, które ma teraz baza, i z typami z modeli (UUID, JSON, UTC)."""
    import sqlalchemy as sa

    known = Base.metadata.tables[name].columns
    return sa.table(
        name,
        *(
            sa.column(c["name"], known[c["name"]].type if c["name"] in known else c["type"])
            for c in inspect(bind).get_columns(name)
        ),
    )


def _by_value(rows) -> list[dict]:
    return sorted((dict(row) for row in rows), key=lambda row: repr(sorted(row.items())))


def _contents(engine, name: str) -> list[dict]:
    with engine.connect() as conn:
        return _by_value(conn.execute(_table(conn, name).select()).mappings())


def check_isolation_migration(
    url: str, *, start: str = "0026", owner: bool = False, prepare=None
) -> None:
    """Migracja 0027 na bazie z danymi: wszystko trafia na konto #1 i nic nie ginie.

    `start` = "0025" to wdrożenie obu migracji etapu 8 naraz (konta jeszcze nie istnieją).
    `owner`: konto #1 założyła już aplikacja. Wspólne dla SQLite i Postgresa (w CI).
    """
    from sqlalchemy.exc import IntegrityError

    from app.accounts import ensure_owner_user
    from app.config import DEFAULT_OWNER_EMAIL, Settings
    from app.db.models import AppUser, BodyWeight, HealthSample, Plan

    engine = create_engine(url)
    if prepare:
        prepare(engine)
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "app" / "db" / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logging"] = False
    command.upgrade(config, start)

    set_log = {"plan_id": 7, "session_key": "t01-D1", "ex_index": 0, "kg": 150.0, "done": True}
    with engine.begin() as conn:
        for name, rows in {**ROWS_BEFORE_0027, "set_log": [set_log]}.items():
            conn.execute(_table(conn, name).insert(), rows)
        conn.execute(text("UPDATE training_settings SET track_gym = :on"), {"on": True})
        if owner:
            account = {
                "id": 1,
                "email": "ja@example.com",
                "password_hash": "moj-hash",
                "tier": "pro",
                "is_admin": True,
                "created_at": AT,
            }
            conn.execute(_table(conn, "app_user").insert(), account)
    before = {name: _contents(engine, name) for name in (*ROWS_BEFORE_0027, "training_settings")}

    command.upgrade(config, "head")
    single = ("training_settings", "coach_settings", "meet_week")  # tu `id = 1` znika
    for name, rows in before.items():
        expected = [{"user_id": 1, **row} for row in rows]
        if name in single:
            assert [row.pop("id") for row in expected] == [1], name
        assert _contents(engine, name) == _by_value(expected), name
    assert len(before["health_sample"]) == 2 and before["training_settings"][0]["track_gym"]
    assert [row["kg"] for row in _contents(engine, "set_log")] == [150]  # dziennik przy planie

    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as db:
        placed = db.get(AppUser, 1)
        assert (placed.tier, placed.is_admin) == ("pro", True)
        assert (placed.email, placed.password_hash) == (
            ("ja@example.com", "moj-hash") if owner else (DEFAULT_OWNER_EMAIL, "")
        )
        settings = Settings(_env_file=None, owner_email="ja@example.com", app_password_hash="h")
        completed = ensure_owner_user(db, settings)  # aplikacja uzupełnia puste konto
        assert completed.email == "ja@example.com"
        assert completed.password_hash == ("moj-hash" if owner else "h")
        friend = AppUser(email="kolega@example.com", password_hash="h")
        db.add(friend)
        db.commit()
        assert friend.id == 2  # licznik id stoi za kontem #1

        # Te same klucze naturalne na drugim koncie, ale nie dwa razy na jednym.
        weight = {"date": AT.date(), "kg": 90.0}
        sample = {"type": "steps", "starts_at": AT, "source": "Zepp", "value": 1.0}
        db.add_all([BodyWeight(user_id=2, **weight), HealthSample(user_id=2, **sample)])
        db.add(Plan(user_id=2, name="Plan", data={}))
        db.commit()
        db.expunge_all()
        db.add(BodyWeight(user_id=1, **weight))
        with pytest.raises(IntegrityError):
            db.commit()

    # Powrót do 0026 zostawia dane właściciela w starym kształcie.
    command.downgrade(config, "0026")
    for name, rows in before.items():
        assert _contents(engine, name) == rows, name
    command.upgrade(config, "head")
    assert [row["user_id"] for row in _contents(engine, "body_weight")] == [1]
    engine.dispose()


ISOLATION_CASES = [("0026", False), ("0026", True), ("0025", False)]


@pytest.mark.parametrize(("start", "owner"), ISOLATION_CASES)
def test_isolation_migration_keeps_data(tmp_path, start, owner):
    check_isolation_migration(f"sqlite:///{tmp_path / 'iso.db'}", start=start, owner=owner)


def test_isolation_migration_on_empty_database(tmp_path):
    """Nowa instalacja: `upgrade head` od zera, potem konto #1 zakłada aplikacja."""
    from app.accounts import ensure_owner_user
    from app.config import Settings

    url = f"sqlite:///{tmp_path / 'empty.db'}"
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "app" / "db" / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logging"] = False
    command.upgrade(config, "head")
    engine = create_engine(url)
    with sessionmaker(engine)() as db:
        settings = Settings(_env_file=None, owner_email="ja@example.com", app_password_hash="h")
        user = ensure_owner_user(db, settings)
        assert (user.id, user.email, user.password_hash) == (1, "ja@example.com", "h")
    engine.dispose()


# ---------- migracja 0028: dieta, profil i produkty (etap 8, krok 3) ----------

NIGHT = dt.datetime(2026, 12, 2, 21, 15, tzinfo=dt.UTC)
MEAL_ID, SUPPLEMENT_ID = uuid.UUID(int=0xA1), uuid.UUID(int=0xB1)
# (id, origin, barcode, client_id, favorite_at) i oczekiwany właściciel po migracji.
FOODS_BEFORE_0028 = [
    ((1, "off", "5900000000015", None, AT), None),
    ((2, "fdc", None, None, None), None),
    ((3, "user", "5901234123457", None, None), None),
    ((4, "ai_label", "4006381333931", None, NIGHT), None),
    ((5, "user", None, WATER_CLIENT_ID, NIGHT), None),
    *(
        ((6 + i, "user", None, drink.client_id, None), None)
        for i, drink in enumerate(BUILTIN_DRINKS)
    ),
    ((20, "user", None, uuid.UUID(int=0xC1), AT), 1),
    ((21, "user", None, None, None), 1),
    ((22, "ai_label", None, uuid.UUID(int=0xC2), None), 1),
    ((23, "ai", None, None, NIGHT), 1),
    ((24, "off", None, None, None), None),  # stary produkt z OFF bez kodu zostaje wspólny
]


def _diet_rows_before_0028(run_id: int | None) -> dict[str, list[dict]]:
    """Wiersze we wszystkich tabelach diety i profilu w kształcie z 0027."""
    macros = {"kcal": 100.0, "protein_g": 5.0, "fat_g": None}
    entry = {
        "date": AT.date(),
        "meal_slot": "lunch",
        "food_name": "Zupa",
        "amount": 250.0,
        "unit": "g",
        "micros": {"calcium": {"amount": 5, "source": "estimated"}},
        "source": "photo",
        "created_at": AT,
        **macros,
    }
    return {
        "nutrient": [
            {"id": "calcium", "name_pl": "Wapń", "unit": "mg", "grp": "mineral", "rda": 800.0}
        ],
        "food": [
            {
                "id": id_,
                "kind": "packaged",
                "name": f"Produkt {id_}",
                "origin": origin,
                "macro_source": "user",
                "unit": "g",
                "barcode": barcode,
                "client_id": client_id,
                "favorite_at": favorite_at,
                "raw": {"id": id_},
                **macros,
            }
            for (id_, origin, barcode, client_id, favorite_at), _ in FOODS_BEFORE_0028
        ],
        "food_nutrient": [
            {"food_id": id_, "nutrient_id": "calcium", "amount_per_100g": 5.0, "source": "label"}
            for id_ in (1, 23)
        ],
        "food_alias": [{"food_id": 20, "alias": "obiad"}],
        "meal_entry": [
            {"id": uuid.UUID(int=0xD1), "food_id": 23, "ai_run_id": run_id, **entry},
            {"id": uuid.UUID(int=0xD2), "food_id": 1, "ai_run_id": None, **entry},
            {"id": uuid.UUID(int=0xD3), "food_id": None, "ai_run_id": None, **entry},
        ],
        "meal_template": [
            {
                "id": MEAL_ID,
                "name": "Śniadanie",
                "as_dish": True,
                "favorite_at": AT,
                "created_at": AT,
                "updated_at": NIGHT,
            }
        ],
        "meal_template_item": [
            {"meal_id": MEAL_ID, "position": i, "food_id": food_id, "amount": 60.0}
            for i, food_id in enumerate((20, 1))
        ],
        "supplement": [
            {
                "id": SUPPLEMENT_ID,
                "name": "Kreatyna",
                "dose": "5 g",
                "serving_amount": 10.0,
                "taken_amount": 5.0,
                "amount_unit": "g",
                "extras": [{"name": "Kreatyna", "amount": 10, "unit": "g"}],
                "only_on": None,
                "created_at": AT,
                "archived_at": NIGHT,
            }
        ],
        "supplement_nutrient": [
            {
                "supplement_id": SUPPLEMENT_ID,
                "nutrient_id": "calcium",
                "amount": 1.0,
                "label_amount": 2.0,
            }
        ],
        "supplement_intake": [
            {"supplement_id": SUPPLEMENT_ID, "date": AT.date(), "created_at": AT}
        ],
        "daily_target": [
            {"date_from": day, "nutrient_id": key, "min": low, "max": None}
            for day in (dt.date(2026, 11, 1), AT.date())
            for key, low in (("kcal", 2500.0), ("protein_g", None))
        ],
        "user_profile": [
            {
                "id": 1,
                "sex": "male",
                "birth_date": dt.date(1998, 5, 10),
                "height_cm": 180.0,
                "weight_kg": 78.4,
                "goal": "lose",
                "pace_kg_week": 0.5,
                "protein_g_per_kg": None,
                "updated_at": AT,
                "lifestyle": "mixed",
                "steps_per_day": 7000,
                "strength_sessions_week": 4,
                "strength_minutes": 75,
                "cardio_minutes_week": 30,
                "use_measurements": False,
            }
        ],
    }


def _add_account(db, email: str) -> int:
    """Konto dopisane bez modelu, żeby działało też na schemacie sprzed kolejnych kolumn."""
    accounts = _table(db.connection(), "app_user")
    row = {"email": email, "password_hash": "h", "tier": "free", "is_admin": False}
    db.execute(accounts.insert(), row | {"created_at": AT})
    return db.scalar(select(accounts.c.id).where(accounts.c.email == email))


def _add_diet_account(db, email: str) -> int:
    """Drugie konto z danymi pod tymi samymi kluczami naturalnymi co właściciel."""
    from app.db import models as m

    user_id = _add_account(db, email)
    run = m.AiRun(user_id=user_id, task="meal_photo", provider="g", model="m", status="ok")
    private = m.Food(
        id=100 + user_id,  # wiersze testu mają jawne id, więc licznik Postgresa stoi na początku
        owner_id=user_id,
        kind="generic",
        name="Prywatny",
        origin="ai",
        macro_source="estimated",
    )
    meal = m.MealTemplate(id=uuid.uuid4(), user_id=user_id, name="Moje")
    supplement = m.Supplement(id=uuid.uuid4(), user_id=user_id, name="Moje")
    db.add(m.InviteCode(code=f"KOD-{email[:5]}", created_by=1, used_by=user_id, used_at=AT))
    db.add_all([run, private, meal, supplement])
    db.flush()
    calcium = {"nutrient_id": "calcium", "amount": 1.0}
    db.add_all(
        [
            m.FoodNutrient(
                food_id=private.id, nutrient_id="calcium", amount_per_100g=1.0, source="estimated"
            ),
            m.FoodAlias(food_id=private.id, alias="moje"),
            m.UserFoodFavorite(user_id=user_id, food_id=private.id),
            m.UserFoodFavorite(user_id=user_id, food_id=1),
            m.MealEntry(
                id=uuid.uuid4(),
                user_id=user_id,
                date=AT.date(),
                meal_slot="lunch",
                food_id=private.id,
                food_name="Prywatny",
                amount=100,
                source="photo",
                ai_run_id=run.id,
            ),
            m.MealTemplateItem(meal_id=meal.id, position=0, food_id=private.id, amount=10),
            m.SupplementNutrient(supplement_id=supplement.id, **calcium),
            m.SupplementIntake(supplement_id=supplement.id, date=AT.date()),
            m.DailyTarget(user_id=user_id, date_from=AT.date(), nutrient_id="kcal", min=1800),
            m.UserProfile(
                user_id=user_id,
                sex="female",
                birth_date=dt.date(2000, 1, 1),
                height_cm=170,
                weight_kg=60,
                lifestyle="sitting",
                steps_per_day=5000,
                strength_sessions_week=0,
                strength_minutes=60,
                cardio_minutes_week=0,
                goal="maintain",
                pace_kg_week=0,
            ),
        ]
    )
    db.commit()
    return user_id


def check_diet_isolation_migration(
    url: str, *, start: str = "0027", owner: bool = True, prepare=None
) -> None:
    """Migracja 0028 na bazie z danymi we wszystkich tabelach diety i profilu.

    `start` = "0025": wszystkie migracje etapu 8 naraz. `owner` = False: w bazie na 0027 nie ma
    konta #1, więc zakłada je dopiero 0028. Wspólne dla SQLite i Postgresa (w CI).
    """
    from app.config import DEFAULT_OWNER_EMAIL
    from app.db.models import AppUser

    engine = create_engine(url)
    if prepare:
        prepare(engine)
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "app" / "db" / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logging"] = False
    command.upgrade(config, start)

    with engine.begin() as conn:
        if not owner:  # 0027 zakłada konto dla ustawień treningu; tu mają zostać same dane diety
            conn.execute(text("DELETE FROM training_settings"))
            conn.execute(text("DELETE FROM app_user"))
        if owner or start == "0025":
            run = dict(ROWS_BEFORE_0027["ai_run"][0])
            conn.execute(
                _table(conn, "ai_run").insert(), run if start == "0025" else {**run, "user_id": 1}
            )
        source = _diet_rows_before_0028(5 if owner or start == "0025" else None)
        for name, rows in source.items():
            conn.execute(_table(conn, name).insert(), rows)
    before = {name: _contents(engine, name) for name in source}
    assert all(before.values())

    def check_upgraded() -> None:
        for name in ("meal_entry", "meal_template", "supplement", "daily_target"):
            expected = _by_value({"user_id": 1, **row} for row in before[name])
            assert _contents(engine, name) == expected, name
        profile = {**before["user_profile"][0], "user_id": 1}
        assert profile.pop("id") == 1
        assert _contents(engine, "user_profile") == [profile]
        for name in ("nutrient", "food_nutrient", "food_alias", "meal_template_item",
                     "supplement_nutrient", "supplement_intake"):  # fmt: skip
            assert _contents(engine, name) == before[name], name

        owners = {row[0]: owner_id for row, owner_id in FOODS_BEFORE_0028}
        foods = [{**row, "owner_id": owners[row["id"]]} for row in before["food"]]
        for row in foods:
            del row["favorite_at"]
        assert _contents(engine, "food") == _by_value(foods)
        stars = [
            {"user_id": 1, "food_id": row[0], "created_at": row[4]}
            for row, _ in FOODS_BEFORE_0028
            if row[4] is not None
        ]
        assert len(stars) == 5
        assert _contents(engine, "user_food_favorite") == _by_value(stars)

    command.upgrade(config, "head")
    check_upgraded()
    columns = {c["name"] for c in inspect(engine).get_columns("food")}
    assert "favorite_at" not in columns
    indexes = {i["name"] for i in inspect(engine).get_indexes("meal_entry")}
    assert "ix_meal_entry_user_date" in indexes and "ix_meal_entry_date" not in indexes

    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as db:
        placed = db.get(AppUser, 1)
        assert (placed.email, placed.tier, placed.is_admin) == (DEFAULT_OWNER_EMAIL, "pro", True)
        # Usunięcie konta z kompletem danych (wpis ze zdjęcia, prywatny produkt w posiłku,
        # kod zaproszenia) przechodzi na kluczach obcych i nie rusza danych właściciela.
        friend = _add_diet_account(db, "kolega@example.com")
        assert friend == 2  # licznik id stoi za kontem #1
    with engine.connect() as conn:
        if engine.dialect.name == "sqlite":
            conn.exec_driver_sql("PRAGMA foreign_keys=ON")
            assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
        conn.execute(text("DELETE FROM app_user WHERE id = 2"))
        conn.commit()
        used = conn.execute(text("SELECT used_by, used_at FROM invite_code")).one()
        assert used[0] is None and used[1] is not None
        if engine.dialect.name == "sqlite":
            conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
    check_upgraded()

    # Powrót do 0027 zostawia dane właściciela w starym kształcie i produkty wspólne.
    with factory() as db:
        _add_diet_account(db, "druga@example.com")
    command.downgrade(config, "0027")
    for name, rows in before.items():
        assert _contents(engine, name) == rows, name
    assert "user_food_favorite" not in inspect(engine).get_table_names()
    command.upgrade(config, "head")
    check_upgraded()
    engine.dispose()


DIET_CASES = [("0027", True), ("0027", False), ("0025", True)]


@pytest.mark.parametrize(("start", "owner"), DIET_CASES)
def test_diet_isolation_migration_keeps_data(tmp_path, start, owner):
    check_diet_isolation_migration(f"sqlite:///{tmp_path / 'diet.db'}", start=start, owner=owner)


# ---------- migracja 0029: token Skrótów na konto (etap 8, krok 4) ----------


def check_ingest_token_migration(url: str, prepare=None) -> None:
    """Dane sprzed 0029 zostają, hash tokenu jest unikalny, a usunięcie produktu zostawia wpis.

    Wspólne dla SQLite i Postgresa (w CI).
    """
    from sqlalchemy.exc import IntegrityError

    engine = create_engine(url)
    if prepare:
        prepare(engine)
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "app" / "db" / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logging"] = False
    command.upgrade(config, "0028")
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as db:
        assert db.scalar(text("SELECT id FROM app_user")) == 1  # konto założone przez 0027
        db.execute(
            _table(engine, "nutrient").insert(),
            {"id": "calcium", "name_pl": "Wapń", "unit": "mg", "grp": "mineral"},
        )
        db.execute(
            _table(engine, "food").insert(),
            {
                "id": 1,
                "kind": "generic",
                "name": "Woda",
                "origin": "user",
                "unit": "ml",
                "macro_source": "user",
            },
        )
        _add_account(db, "bez-danych@example.com")
        db.commit()
        assert _add_diet_account(db, "kolega@example.com") == 3
    names = ("app_user", "food", "meal_entry", "meal_template_item", "user_food_favorite")
    before = {name: _contents(engine, name) for name in names}
    assert before["meal_entry"][0]["food_id"] is not None

    def food_rule() -> str | None:
        keys = inspect(engine).get_foreign_keys("meal_entry")
        key = next(k for k in keys if k["constrained_columns"] == ["food_id"])
        return key["options"].get("ondelete")

    def token_indexes() -> list[dict]:
        return [
            i for i in inspect(engine).get_indexes("app_user")
            if i["column_names"] == ["ingest_token_hash"]
        ]  # fmt: skip

    def set_hash(user_id: int, value: str | None) -> None:
        with engine.begin() as conn:
            conn.execute(
                text("UPDATE app_user SET ingest_token_hash = :v WHERE id = :id"),
                {"v": value, "id": user_id},
            )

    for _ in range(2):  # drugi raz po cofnięciu do 0028
        assert food_rule() is None and token_indexes() == []
        command.upgrade(config, "0029")
        assert {name: _contents(engine, name) for name in names} == before
        assert food_rule() == "SET NULL"
        assert [(i["name"], bool(i["unique"])) for i in token_indexes()] == [
            ("ux_app_user_ingest_token_hash", True)
        ]
        indexes = {i["name"] for i in inspect(engine).get_indexes("meal_entry")}
        assert "ix_meal_entry_user_date" in indexes

        set_hash(2, "a" * 64)  # pozostałe konta mają NULL i nie kolidują
        with pytest.raises(IntegrityError):
            set_hash(3, "a" * 64)
        set_hash(3, "b" * 64)
        set_hash(2, None)
        set_hash(3, None)
        command.downgrade(config, "0028")
        assert {name: _contents(engine, name) for name in names} == before
    command.upgrade(config, "head")

    with engine.connect() as conn:
        if engine.dialect.name == "sqlite":
            conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        entry = before["meal_entry"][0]
        conn.execute(text("DELETE FROM food WHERE id = :id"), {"id": entry["food_id"]})
        conn.commit()
        if engine.dialect.name == "sqlite":
            conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
    assert _contents(engine, "meal_entry") == [{**entry, "food_id": None}]
    engine.dispose()


def test_ingest_token_migration(tmp_path):
    check_ingest_token_migration(f"sqlite:///{tmp_path / 'token.db'}")


def test_account_name_migration(tmp_path):
    """0030: istniejące konta zostają bez zmian i bez imienia, cofnięcie usuwa tylko kolumnę."""
    url = f"sqlite:///{tmp_path / 'name.db'}"
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "app" / "db" / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logging"] = False
    command.upgrade(config, "0029")
    engine = create_engine(url)
    with sessionmaker(engine)() as db:
        _add_account(db, "kolega@example.com")
        db.commit()
    before = _contents(engine, "app_user")
    command.upgrade(config, "0030")
    assert _contents(engine, "app_user") == [{**row, "name": None} for row in before]
    command.downgrade(config, "0029")
    assert _contents(engine, "app_user") == before
    engine.dispose()


def test_shared_foods_alone_do_not_need_an_owner(tmp_path):
    """Sama woda w bazie bez kont: migracja nie zakłada konta na zapas."""
    url = f"sqlite:///{tmp_path / 'water.db'}"
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "app" / "db" / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logging"] = False
    command.upgrade(config, "0027")
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM training_settings"))
        conn.execute(text("DELETE FROM app_user"))
        water = {**_diet_rows_before_0028(None)["food"][4], "favorite_at": None}
        conn.execute(_table(conn, "food").insert(), water)
    command.upgrade(config, "head")
    assert _contents(engine, "app_user") == []
    assert [row["owner_id"] for row in _contents(engine, "food")] == [None]
    engine.dispose()
