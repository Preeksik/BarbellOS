"""Zapisane analizy wideo przy ćwiczeniu sesji: liczby i miniatury, bez wideo.

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-09 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "technique_result",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("session_key", sa.String(length=16), nullable=False),
        sa.Column("ex_index", sa.Integer(), nullable=False),
        sa.Column("lift", sa.String(length=8), nullable=False),
        sa.Column("analyzed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("reps", JSON, nullable=False),
        sa.Column("thumbs", JSON, nullable=False),
        sa.Column("frames_total", sa.Integer(), nullable=False),
        sa.Column("frames_used", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["plan_id"], ["plan.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_technique_result_plan_id", "technique_result", ["plan_id"])


def downgrade() -> None:
    op.drop_index("ix_technique_result_plan_id", table_name="technique_result")
    op.drop_table("technique_result")
