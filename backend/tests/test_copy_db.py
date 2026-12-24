"""Przenoszenie danych z lokalnej bazy na serwer (`app.tools.copy_db`)."""

import uuid
from datetime import UTC, date, datetime

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.models import (
    AppUser,
    BodyWeight,
    DailyTarget,
    Food,
    MealEntry,
    Nutrient,
    UserFoodFavorite,
)
from app.tools.copy_db import _url, copy, plan_copy

from .test_migrations import BACKEND


def migrated_engine(path):
    url = f"sqlite:///{path}"
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "app" / "db" / "migrations"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configure_logging"] = False
    command.upgrade(config, "head")
    return create_engine(url)


@pytest.fixture
def source(tmp_path):
    engine = migrated_engine(tmp_path / "zrodlo.db")
    with Session(engine) as db:
        db.add(Nutrient(id="calcium", name_pl="Wapń", unit="mg", grp="mineral", rda=800))
        food = Food(kind="packaged", name="Gouda", origin="off", macro_source="label", kcal=356)
        db.add(food)
        db.flush()
        db.add(
            MealEntry(
                id=uuid.uuid4(),
                user_id=1,
                date=date(2026, 11, 18),
                meal_slot="dinner",
                food_id=food.id,
                food_name="Gouda",
                amount=200,
                kcal=712,
                micros={"calcium": {"amount": 1400, "source": "estimated"}},
                source="scan",
                created_at=datetime(2026, 11, 18, 19, tzinfo=UTC),
            )
        )
        day = date(2026, 11, 17)
        db.add(DailyTarget(user_id=1, date_from=day, nutrient_id="kcal", min=2230, max=2230))
        db.commit()
    yield engine
    engine.dispose()


def test_copy_to_empty_server_database(source, tmp_path):
    target = migrated_engine(tmp_path / "serwer.db")
    plan = {name: decision for name, _, decision in plan_copy(source, target)}
    assert plan["food"] == "kopiuj" and plan["meal_entry"] == "kopiuj"

    copied = copy(source, target)
    assert copied["food"] == 1 and copied["meal_entry"] == 1 and copied["nutrient"] == 1
    with Session(target) as db:
        entry = db.scalars(select(MealEntry)).one()
        assert (entry.food_name, entry.kcal) == ("Gouda", 712)
        assert entry.micros["calcium"]["amount"] == 1400
        assert entry.created_at.tzinfo is not None  # daty zostają w UTC ze strefą
        food = Food(kind="packaged", name="Nowy", origin="user", macro_source="user")
        db.add(food)
        db.commit()
        assert food.id == 2  # licznik id kontynuuje po skopiowanych wierszach
    target.dispose()


def test_copies_private_foods_and_favorites(source, tmp_path):
    """Etap 8, krok 3: właściciel produktu i ulubione przechodzą razem z produktami."""
    with Session(source) as db:
        db.add(Food(owner_id=1, kind="generic", name="Zupa", origin="ai", macro_source="estimated"))
        db.commit()
        db.add_all(UserFoodFavorite(user_id=1, food_id=food_id) for food_id in (1, 2))
        db.commit()
    target = migrated_engine(tmp_path / "serwer.db")
    copied = copy(source, target)
    assert (copied["food"], copied["user_food_favorite"]) == (2, 2)
    with Session(target) as db:
        assert [f.owner_id for f in db.scalars(select(Food).order_by(Food.id))] == [None, 1]
        stars = db.scalars(select(UserFoodFavorite).order_by(UserFoodFavorite.food_id)).all()
        assert [(s.user_id, s.food_id) for s in stars] == [(1, 1), (1, 2)]
    target.dispose()


def test_refuses_to_merge_two_histories(source, tmp_path):
    target = migrated_engine(tmp_path / "serwer.db")
    copy(source, target)
    with pytest.raises(SystemExit, match="ma już dane w tabeli"):
        copy(source, target)
    target.dispose()


def test_skips_tables_seeded_by_the_server(source, tmp_path):
    target = migrated_engine(tmp_path / "serwer.db")
    with Session(target) as db:
        db.add(Nutrient(id="calcium", name_pl="Wapń", unit="mg", grp="mineral", rda=800))
        db.commit()
    plan = {name: decision for name, _, decision in plan_copy(source, target)}
    assert plan["nutrient"].startswith("pominięta: serwer wgrywa ją sam")
    assert "nutrient" not in copy(source, target)
    target.dispose()


def test_refuses_accounts_missing_on_the_server(source, tmp_path):
    """Dane należą do kont po numerze (etap 8): bez konta w celu nie miałyby właściciela."""
    target = migrated_engine(tmp_path / "serwer.db")
    with Session(source) as db:
        db.add(BodyWeight(user_id=1, date=date(2026, 11, 18), kg=78))
        db.commit()
    assert copy(source, target)["body_weight"] == 1  # konto #1 jest po obu stronach
    with Session(source) as db:
        db.add(AppUser(email="kolega@example.com", password_hash="h"))
        db.commit()
    empty = migrated_engine(tmp_path / "pusty.db")
    with pytest.raises(SystemExit, match="konta, których nie ma w bazie docelowej"):
        plan_copy(source, empty)
    target.dispose()
    empty.dispose()


def test_refuses_different_migration_versions(source, tmp_path):
    empty = create_engine(f"sqlite:///{tmp_path / 'pusta.db'}")
    with pytest.raises(SystemExit, match="Różne wersje migracji"):
        plan_copy(source, empty)


def test_url_uses_psycopg3():
    assert _url("postgres://u:p@h/db").startswith("postgresql+psycopg://")
    assert _url("sqlite:///./barbellos.db") == "sqlite:///./barbellos.db"
