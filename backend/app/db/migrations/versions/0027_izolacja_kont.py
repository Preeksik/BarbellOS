"""Dane osobne dla każdego konta: trening, zdrowie, Coach i licznik AI (etap 8, krok 2).

Każda z dziesięciu tabel dostaje `user_id`, a istniejące wiersze przechodzą na konto #1
(dotychczasowy właściciel). Tabele z jednym wierszem (`id = 1`) i z kluczem z daty albo próbki
są przepisywane, bo zmienia się ich klucz główny.

Migracje 0026 i 0027 mogą pójść jednym `alembic upgrade head`, zanim aplikacja założy konto #1.
Dlatego, gdy są dane do przypisania, migracja sama wstawia konto #1 bez hasła i z domyślnym
e-mailem. `app.accounts.ensure_owner_user` uzupełnia je przy starcie z OWNER_EMAIL
i APP_PASSWORD_HASH.

Revision ID: 0027
Revises: 0026
Create Date: 2026-12-23 10:00:00
"""

import datetime as dt
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0027"
down_revision: str | None = "0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(JSONB(), "postgresql")
OWNER_ID = 1
OWNER_EMAIL = "owner@barbellos.local"  # `DEFAULT_OWNER_EMAIL` w chwili tej migracji

# Tabele z nową kolumną (klucz główny bez zmian) i tabele ze zmienionym kluczem.
EXTENDED = ("plan", "caffeine_dose", "ai_run", "coach_note")
REBUILT = (
    "training_settings",
    "coach_settings",
    "health_sample",
    "body_weight",
    "meet_week",
    "meet_week_check",
)
PLAN_CHILDREN = ("plan_settings", "session_log", "session_move", "set_log", "technique_result")


def _columns(table: str) -> list[sa.Column]:
    """Kolumny tabeli bez klucza konta (przed zmianą i po niej te same)."""
    return {
        "training_settings": lambda: [
            sa.Column("track_gym", sa.Boolean(), server_default=sa.false(), nullable=False),
        ],
        "coach_settings": lambda: [sa.Column("share_health", sa.Boolean(), nullable=False)],
        "health_sample": lambda: [
            sa.Column("type", sa.String(24), nullable=False),
            sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("source", sa.String(64), nullable=False),
            sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("value", sa.Double(), nullable=True),
            sa.Column("label", sa.String(32), nullable=True),
            sa.Column("unit", sa.String(16), nullable=True),
            sa.Column(
                "received_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
        ],
        "body_weight": lambda: [
            sa.Column("date", sa.Date(), nullable=False),
            sa.Column("kg", sa.Float(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        ],
        "meet_week": lambda: [
            sa.Column("threshold_percent", sa.Float(), nullable=False),
            sa.Column("days", JSON, nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        ],
        "meet_week_check": lambda: [
            sa.Column("date", sa.Date(), nullable=False),
            sa.Column("field", sa.String(16), nullable=False),
        ],
    }[table]()


# Klucz naturalny obok konta; puste = tabela z jednym wierszem na konto (wcześniej `id = 1`).
NATURAL_KEY = {
    "training_settings": [],
    "coach_settings": [],
    "health_sample": ["type", "starts_at", "source"],
    "body_weight": ["date"],
    "meet_week": [],
    "meet_week_check": ["date", "field"],
}


def _postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def _set_aside(table: str) -> str:
    """Odkłada tabelę pod inną nazwę. Na Postgresie także nazwę klucza, żeby nowa ją dostała."""
    old = f"{table}_old"
    op.rename_table(table, old)
    if _postgres():
        op.execute(f"ALTER TABLE {old} RENAME CONSTRAINT {table}_pkey TO {old}_pkey")
    return old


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
    if not any(
        bind.execute(sa.select(sa.literal(1)).select_from(sa.table(name)).limit(1)).first()
        for name in (*EXTENDED, *REBUILT)
    ):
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


def upgrade() -> None:
    _ensure_owner()
    _sync_user_sequence()

    for table in EXTENDED:
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("user_id", sa.Integer(), nullable=True))
        op.execute(f"UPDATE {table} SET user_id = {OWNER_ID}")
        with op.batch_alter_table(table) as batch:
            batch.alter_column("user_id", existing_type=sa.Integer(), nullable=False)
            batch.create_foreign_key(
                f"{table}_user_id_fkey", "app_user", ["user_id"], ["id"], ondelete="CASCADE"
            )
    op.create_index("ix_plan_user_id", "plan", ["user_id"])
    op.drop_index("ix_caffeine_dose_date", table_name="caffeine_dose")
    op.create_index("ix_caffeine_dose_user_date", "caffeine_dose", ["user_id", "date"])
    op.create_index("ix_ai_run_user_created", "ai_run", ["user_id", "created_at"])
    op.drop_index("ux_coach_note_date_scope", table_name="coach_note")
    op.create_index(
        "ux_coach_note_user_date_scope", "coach_note", ["user_id", "date", "scope"], unique=True
    )

    for table in REBUILT:
        old = _set_aside(table)
        columns = _columns(table)
        names = ", ".join(c.name for c in columns)
        op.create_table(
            table,
            sa.Column("user_id", sa.Integer(), nullable=False),
            *columns,
            sa.ForeignKeyConstraint(["user_id"], ["app_user.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("user_id", *NATURAL_KEY[table]),
        )
        op.execute(f"INSERT INTO {table} (user_id, {names}) SELECT {OWNER_ID}, {names} FROM {old}")
        op.drop_table(old)


def downgrade() -> None:
    """Powrót do jednego użytkownika: zostają dane konta #1, dane innych kont są usuwane,
    bo stare klucze (np. sama data) nie mieszczą dwóch osób."""
    for table in REBUILT:
        old = _set_aside(table)
        columns = _columns(table)
        names = ", ".join(c.name for c in columns)
        key = NATURAL_KEY[table]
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

    # SQLite nie pilnuje kluczy obcych, więc zależne wiersze usuwamy jawnie.
    for child in PLAN_CHILDREN:
        op.execute(
            f"DELETE FROM {child} WHERE plan_id IN "
            f"(SELECT id FROM plan WHERE user_id <> {OWNER_ID})"
        )
    op.execute(
        "UPDATE meal_entry SET ai_run_id = NULL WHERE ai_run_id IN "
        f"(SELECT id FROM ai_run WHERE user_id <> {OWNER_ID})"
    )
    for table in ("coach_note", "caffeine_dose", "ai_run", "plan"):
        op.execute(f"DELETE FROM {table} WHERE user_id <> {OWNER_ID}")

    op.drop_index("ux_coach_note_user_date_scope", table_name="coach_note")
    op.drop_index("ix_ai_run_user_created", table_name="ai_run")
    op.drop_index("ix_caffeine_dose_user_date", table_name="caffeine_dose")
    op.drop_index("ix_plan_user_id", table_name="plan")
    for table in EXTENDED:
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(f"{table}_user_id_fkey", type_="foreignkey")
            batch.drop_column("user_id")
    op.create_index("ix_caffeine_dose_date", "caffeine_dose", ["date"])
    op.create_index("ux_coach_note_date_scope", "coach_note", ["date", "scope"], unique=True)
