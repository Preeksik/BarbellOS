"""Coach (etap 5): treść notatki, fakty z chwili zapisu i zgoda na dane zdrowotne.

Revision ID: 0015
Revises: 0014
Create Date: 2026-11-29 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "coach_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("share_health", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    # Kolumny puste: tabela istnieje od migracji 0001, a dotąd nic do niej nie pisało.
    op.add_column("coach_note", sa.Column("body", JSON, nullable=True))
    op.add_column("coach_note", sa.Column("facts", JSON, nullable=True))
    op.add_column("coach_note", sa.Column("created_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ux_coach_note_date_scope", "coach_note", ["date", "scope"], unique=True)


def downgrade() -> None:
    op.drop_index("ux_coach_note_date_scope", table_name="coach_note")
    op.drop_column("coach_note", "created_at")
    op.drop_column("coach_note", "facts")
    op.drop_column("coach_note", "body")
    op.drop_table("coach_settings")
