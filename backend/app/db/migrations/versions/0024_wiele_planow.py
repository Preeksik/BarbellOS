"""Wiele planów treningowych (etap 7, krok 1B): tryb, źródło, aktywny, archiwum.

Istniejący plan (dotąd jedyny) staje się aktywnym planem trójbojowym z importu. Dziennik,
przełożenia, ustawienia i analizy wideo już mają `plan_id`, więc zostają przy nim.

Revision ID: 0024
Revises: 0023
Create Date: 2026-12-14 10:00:00
"""

import datetime as dt
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0024"
down_revision: str | None = "0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "plan",
        sa.Column("mode", sa.String(16), server_default="powerlifting", nullable=False),
    )
    op.add_column(
        "plan", sa.Column("source", sa.String(16), server_default="import", nullable=False)
    )
    op.add_column(
        "plan", sa.Column("is_active", sa.Boolean(), server_default=sa.false(), nullable=False)
    )
    op.add_column("plan", sa.Column("created_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("plan", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))

    plan = sa.table(
        "plan",
        sa.column("id", sa.Integer),
        sa.column("is_active", sa.Boolean),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    # Znacznik nadaje aplikacja, nie baza (`now()` nie istnieje w SQLite, AGENTS.md, zasada 10).
    op.execute(plan.update().values(created_at=dt.datetime.now(dt.UTC)))
    first = sa.select(sa.func.min(plan.c.id)).scalar_subquery()
    op.execute(plan.update().where(plan.c.id == first).values(is_active=True))
    with op.batch_alter_table("plan") as batch:
        batch.alter_column("created_at", existing_type=sa.DateTime(timezone=True), nullable=False)


def downgrade() -> None:
    with op.batch_alter_table("plan") as batch:
        batch.drop_column("archived_at")
        batch.drop_column("created_at")
        batch.drop_column("is_active")
        batch.drop_column("source")
        batch.drop_column("mode")
