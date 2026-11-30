"""Dania: kilka wpisów jako jedna pozycja w Diecie, ulubione posiłki.

Revision ID: 0017
Revises: 0016
Create Date: 2026-11-30 18:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("meal_entry", sa.Column("dish_id", sa.Uuid(), nullable=True))
    op.add_column("meal_entry", sa.Column("dish_name", sa.String(length=120), nullable=True))
    op.add_column(
        "meal_template",
        sa.Column("as_dish", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "meal_template", sa.Column("favorite_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("meal_template", "favorite_at")
    op.drop_column("meal_template", "as_dish")
    op.drop_column("meal_entry", "dish_name")
    op.drop_column("meal_entry", "dish_id")
