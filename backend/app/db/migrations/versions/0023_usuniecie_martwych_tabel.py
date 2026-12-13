"""Usunięcie nieużywanych tabel: health_daily (dane dnia liczy kod z health_sample) i
offline_probe (próba D z etapu 0, zastąpiona prawdziwą kolejką zapisów).

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-13 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_table("health_daily")
    op.drop_table("offline_probe")


def downgrade() -> None:
    op.create_table(
        "offline_probe",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("client_created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("note", sa.String(length=128), nullable=True),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "health_daily",
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("sleep_min", sa.Double(), nullable=True),
        sa.Column("sleep_deep_min", sa.Double(), nullable=True),
        sa.Column("sleep_rem_min", sa.Double(), nullable=True),
        sa.Column("hrv_ms", sa.Double(), nullable=True),
        sa.Column("resting_hr", sa.Double(), nullable=True),
        sa.Column("weight_kg", sa.Double(), nullable=True),
        sa.Column("steps", sa.Double(), nullable=True),
        sa.Column("active_kcal", sa.Double(), nullable=True),
        sa.Column("readiness", sa.String(length=16), nullable=True),
        sa.Column(
            "factors",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("date"),
    )
