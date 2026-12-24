"""Dieta, profil i cele osobne dla każdego konta, produkty wspólne i prywatne (etap 8, krok 3).

Dziennik, zapisane posiłki, suplementy, cele i profil dostają `user_id`, a istniejące wiersze
przechodzą na konto #1 (dotychczasowy właściciel). `food` dostaje `owner_id`: puste oznacza
produkt wspólny (OFF, USDA, każdy produkt z kodem kreskowym, wbudowana woda i napoje),
wypełnione produkt prywatny (własny bez kodu i szacunek AI). Ulubione przechodzą z kolumny
`food.favorite_at` do tabeli `user_food_favorite`.

Klucze obce, na których zatrzymałoby się usunięcie konta, dostają regułę usuwania:
`meal_entry.ai_run_id` i `invite_code.used_by` (SET NULL) oraz `meal_template_item.food_id`
(CASCADE: składnik posiłku może być prywatnym produktem usuwanego konta, a Postgres usuwa
produkty i posiłki w kolejności zakładania kluczy, więc produkt może zniknąć pierwszy).

Tak jak w 0027 konto #1 może jeszcze nie istnieć (kilka migracji jednym `upgrade head`):
wtedy zakłada je migracja, a e-mail i hasło uzupełnia `app.accounts.ensure_owner_user`.

Revision ID: 0028
Revises: 0027
Create Date: 2026-12-24 12:00:00
"""

import datetime as dt
import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0028"
down_revision: str | None = "0027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OWNER_ID = 1
OWNER_EMAIL = "owner@barbellos.local"  # `DEFAULT_OWNER_EMAIL` w chwili tej migracji

# Produkty zakładane przez serwer w chwili tej migracji: `WATER_CLIENT_ID` (core/fluids.py)
# i `BUILTIN_DRINKS` (core/caffeine.py). Mają origin 'user', ale są wspólne.
BUILTIN_CLIENT_IDS = [
    uuid.UUID(f"5f0c1a52-6b1e-4f43-9d0e-77a7e1f0d{n}") for n in ("001", "101", "102", "103", "104")
]

EXTENDED = {  # tabela -> indeks z kontem
    "meal_entry": ("ix_meal_entry_user_date", ["user_id", "date"]),
    "meal_template": ("ix_meal_template_user_id", ["user_id"]),
    "supplement": ("ix_supplement_user_id", ["user_id"]),
}
# Zmiana reguły usuwania: (tabela, kolumna, tabela wskazywana, reguła).
DELETE_RULES = (
    ("meal_entry", "ai_run_id", "ai_run", "SET NULL"),
    ("meal_template_item", "food_id", "food", "CASCADE"),
    ("invite_code", "used_by", "app_user", "SET NULL"),
)
# SQLite nie nazywa kluczy obcych; ta reguła daje im nazwy jak na Postgresie.
NAMING = {"fk": "%(table_name)s_%(column_0_name)s_fkey"}

FOOD = sa.table(
    "food",
    sa.column("id", sa.Integer()),
    sa.column("origin", sa.String()),
    sa.column("barcode", sa.String()),
    sa.column("client_id", sa.Uuid()),
    sa.column("owner_id", sa.Integer()),
    sa.column("favorite_at", sa.DateTime(timezone=True)),
)
FAVORITE = sa.table(
    "user_food_favorite",
    sa.column("user_id", sa.Integer()),
    sa.column("food_id", sa.Integer()),
    sa.column("created_at", sa.DateTime(timezone=True)),
)


def _private_food() -> sa.ColumnElement[bool]:
    """Szacunek AI albo własny produkt bez kodu, który nie jest wbudowany."""
    return sa.or_(
        FOOD.c.origin == "ai",
        sa.and_(
            FOOD.c.origin.in_(("user", "ai_label")),
            FOOD.c.barcode.is_(None),
            sa.or_(FOOD.c.client_id.is_(None), FOOD.c.client_id.not_in(BUILTIN_CLIENT_IDS)),
        ),
    )


def _postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def _ensure_owner() -> None:
    """Konto #1 dla istniejących danych, jeśli aplikacja jeszcze go nie założyła."""
    bind = op.get_bind()
    users = sa.table(
        "app_user",
        *(sa.column(c) for c in ("id", "email", "password_hash", "tier", "is_admin")),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    if bind.execute(sa.select(users.c.id).where(users.c.id == OWNER_ID)).first():
        return
    owned = [
        sa.select(sa.literal(1)).select_from(sa.table(name))
        for name in (*EXTENDED, "daily_target", "user_profile")
    ]
    # Same produkty wspólne nie potrzebują właściciela.
    owned.append(
        sa.select(FOOD.c.id).where(sa.or_(_private_food(), FOOD.c.favorite_at.is_not(None)))
    )
    if not any(bind.execute(query.limit(1)).first() for query in owned):
        return
    bind.execute(
        users.insert().values(
            id=OWNER_ID,
            email=OWNER_EMAIL,
            password_hash="",
            tier="pro",
            is_admin=True,
            created_at=dt.datetime.now(dt.UTC),
        )
    )


def _sync_user_sequence() -> None:
    """Jawne id nie przesuwa licznika Postgresa: bez tego pierwsza rejestracja dostałaby id 1."""
    bind = op.get_bind()
    if _postgres() and bind.execute(sa.text("SELECT 1 FROM app_user LIMIT 1")).first():
        op.execute(
            "SELECT setval(pg_get_serial_sequence('app_user', 'id'), "
            "(SELECT max(id) FROM app_user))"
        )


def _set_aside(table: str) -> str:
    """Odkłada tabelę pod inną nazwę. Na Postgresie także nazwę klucza, żeby nowa ją dostała."""
    old = f"{table}_old"
    op.rename_table(table, old)
    if _postgres():
        op.execute(f"ALTER TABLE {old} RENAME CONSTRAINT {table}_pkey TO {old}_pkey")
    return old


def _target_columns() -> list[sa.Column]:
    return [
        sa.Column("date_from", sa.Date(), nullable=False),
        sa.Column("nutrient_id", sa.String(32), nullable=False),
        sa.Column("min", sa.Double(), nullable=True),
        sa.Column("max", sa.Double(), nullable=True),
    ]


def _profile_columns() -> list[sa.Column]:
    def count(name: str, default: str) -> sa.Column:
        return sa.Column(name, sa.Integer(), server_default=default, nullable=False)

    return [
        sa.Column("sex", sa.String(8), nullable=False),
        sa.Column("birth_date", sa.Date(), nullable=False),
        sa.Column("height_cm", sa.Double(), nullable=False),
        sa.Column("weight_kg", sa.Double(), nullable=False),
        sa.Column("goal", sa.String(8), nullable=False),
        sa.Column("pace_kg_week", sa.Double(), nullable=False),
        sa.Column("protein_g_per_kg", sa.Double(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lifestyle", sa.String(16), server_default="sitting", nullable=False),
        count("steps_per_day", "5000"),
        count("strength_sessions_week", "0"),
        count("strength_minutes", "60"),
        count("cardio_minutes_week", "0"),
        sa.Column("use_measurements", sa.Boolean(), server_default=sa.true(), nullable=False),
    ]


# Tabele ze zmienionym kluczem głównym: kolumny i klucz naturalny obok konta.
REBUILT = {
    "daily_target": (_target_columns, ["date_from", "nutrient_id"]),
    "user_profile": (_profile_columns, []),  # jeden wiersz na konto, wcześniej `id = 1`
}


def _set_delete_rules(new: bool) -> None:
    for table, column, target, rule in DELETE_RULES:
        name = f"{table}_{column}_fkey"
        with op.batch_alter_table(table, naming_convention=NAMING) as batch:
            batch.drop_constraint(name, type_="foreignkey")
            batch.create_foreign_key(name, target, [column], ["id"], ondelete=rule if new else None)


def upgrade() -> None:
    _ensure_owner()
    _sync_user_sequence()

    op.drop_index("ix_meal_entry_date", table_name="meal_entry")
    for table, (index, columns) in EXTENDED.items():
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("user_id", sa.Integer(), nullable=True))
        op.execute(f"UPDATE {table} SET user_id = {OWNER_ID}")
        with op.batch_alter_table(table) as batch:
            batch.alter_column("user_id", existing_type=sa.Integer(), nullable=False)
            batch.create_foreign_key(
                f"{table}_user_id_fkey", "app_user", ["user_id"], ["id"], ondelete="CASCADE"
            )
        op.create_index(index, table, columns)

    for table, (make_columns, key) in REBUILT.items():
        old = _set_aside(table)
        columns = make_columns()
        names = ", ".join(c.name for c in columns)
        op.create_table(
            table,
            sa.Column("user_id", sa.Integer(), nullable=False),
            *columns,
            sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("user_id", *key),
        )
        op.execute(f"INSERT INTO {table} (user_id, {names}) SELECT {OWNER_ID}, {names} FROM {old}")
        op.drop_table(old)

    with op.batch_alter_table("food") as batch:
        batch.add_column(sa.Column("owner_id", sa.Integer(), nullable=True))
    op.execute(FOOD.update().where(_private_food()).values(owner_id=OWNER_ID))
    op.create_table(
        "user_food_favorite",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("food_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["food_id"], ["food.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "food_id"),
    )
    op.execute(
        FAVORITE.insert().from_select(
            ["user_id", "food_id", "created_at"],
            sa.select(sa.literal(OWNER_ID), FOOD.c.id, FOOD.c.favorite_at).where(
                FOOD.c.favorite_at.is_not(None)
            ),
        )
    )
    with op.batch_alter_table("food") as batch:
        batch.drop_column("favorite_at")
        batch.create_foreign_key(
            "food_owner_id_fkey", "app_user", ["owner_id"], ["id"], ondelete="CASCADE"
        )
    op.create_index("ix_food_owner_id", "food", ["owner_id"])

    _set_delete_rules(new=True)


def downgrade() -> None:
    """Powrót do wspólnej diety: zostają dane konta #1 i produkty wspólne, a dane innych kont
    są usuwane, bo bez `user_id` trafiłyby do dziennika właściciela."""
    _set_delete_rules(new=False)

    # SQLite nie pilnuje kluczy obcych, więc zależne wiersze usuwamy jawnie.
    for child, column, parent in (
        ("meal_template_item", "meal_id", "meal_template"),
        ("supplement_nutrient", "supplement_id", "supplement"),
        ("supplement_intake", "supplement_id", "supplement"),
    ):
        op.execute(
            f"DELETE FROM {child} WHERE {column} IN "
            f"(SELECT id FROM {parent} WHERE user_id <> {OWNER_ID})"
        )
    for table in EXTENDED:
        op.execute(f"DELETE FROM {table} WHERE user_id <> {OWNER_ID}")
    op.execute(f"DELETE FROM user_food_favorite WHERE user_id <> {OWNER_ID}")
    for child in ("food_nutrient", "food_alias"):
        op.execute(
            f"DELETE FROM {child} WHERE food_id IN "
            f"(SELECT id FROM food WHERE owner_id <> {OWNER_ID})"
        )
    op.execute(f"DELETE FROM food WHERE owner_id <> {OWNER_ID}")

    op.drop_index("ix_food_owner_id", table_name="food")
    with op.batch_alter_table("food") as batch:
        batch.drop_constraint("food_owner_id_fkey", type_="foreignkey")
        batch.drop_column("owner_id")
        batch.add_column(sa.Column("favorite_at", sa.DateTime(timezone=True), nullable=True))
    op.execute(
        FOOD.update()
        .where(FOOD.c.id.in_(sa.select(FAVORITE.c.food_id)))
        .values(
            favorite_at=sa.select(FAVORITE.c.created_at)
            .where(FAVORITE.c.food_id == FOOD.c.id)
            .scalar_subquery()
        )
    )
    op.drop_table("user_food_favorite")

    for table, (make_columns, key) in REBUILT.items():
        old = _set_aside(table)
        columns = make_columns()
        names = ", ".join(c.name for c in columns)
        op.create_table(
            table,
            *([] if key else [sa.Column("id", sa.Integer(), nullable=False)]),
            *columns,
            sa.PrimaryKeyConstraint(*(key or ["id"])),
        )
        target, picked = (names, names) if key else (f"id, {names}", f"1, {names}")
        op.execute(
            f"INSERT INTO {table} ({target}) SELECT {picked} FROM {old} WHERE user_id = {OWNER_ID}"
        )
        op.drop_table(old)

    for table, (index, _) in EXTENDED.items():
        op.drop_index(index, table_name=table)
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(f"{table}_user_id_fkey", type_="foreignkey")
            batch.drop_column("user_id")
    op.create_index("ix_meal_entry_date", "meal_entry", ["date"])
