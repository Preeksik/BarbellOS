"""Osobny token Skrótów na konto (etap 8, krok 4).

`app_user.ingest_token_hash` dostaje indeks unikalny: import znajduje konto po hashu tokenu,
więc dwa konta nie mogą mieć tego samego. Konta bez tokenu mają NULL, a NULL-e nie kolidują
ani w SQLite, ani w Postgresie.

Przy okazji `meal_entry.food_id` dostaje `ON DELETE SET NULL`: wpis ma własną nazwę
i zamrożone wartości, więc usunięcie produktu nie może go zatrzymać ani usunąć.

Revision ID: 0029
Revises: 0028
Create Date: 2026-12-24 18:00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0029"
down_revision: str | None = "0028"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TOKEN_INDEX = "ux_app_user_ingest_token_hash"
# SQLite nie nazywa kluczy obcych; ta reguła daje im nazwy jak na Postgresie.
NAMING = {"fk": "%(table_name)s_%(column_0_name)s_fkey"}


def _entry_food_key(ondelete: str | None) -> None:
    with op.batch_alter_table("meal_entry", naming_convention=NAMING) as batch:
        batch.drop_constraint("meal_entry_food_id_fkey", type_="foreignkey")
        batch.create_foreign_key(
            "meal_entry_food_id_fkey", "food", ["food_id"], ["id"], ondelete=ondelete
        )


def upgrade() -> None:
    op.create_index(TOKEN_INDEX, "app_user", ["ingest_token_hash"], unique=True)
    _entry_food_key("SET NULL")


def downgrade() -> None:
    _entry_food_key(None)
    op.drop_index(TOKEN_INDEX, table_name="app_user")
