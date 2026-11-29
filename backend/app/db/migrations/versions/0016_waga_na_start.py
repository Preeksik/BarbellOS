"""Waga na start: ręczne wpisy masy ciała, szablon tygodnia startowego, odhaczenia.

Revision ID: 0016
Revises: 0015
Create Date: 2026-11-30 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "body_weight",
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("kg", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("date"),
    )
    op.create_table(
        "meet_week",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("threshold_percent", sa.Float(), nullable=False),
        sa.Column("days", JSON, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "meet_week_check",
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("field", sa.String(length=16), nullable=False),
        sa.PrimaryKeyConstraint("date", "field"),
    )


def downgrade() -> None:
    op.drop_table("meet_week_check")
    op.drop_table("meet_week")
    op.drop_table("body_weight")
