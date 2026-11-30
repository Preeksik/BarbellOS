"""Suplementy: porcja z etykiety, składniki spoza słownika, suplement jednorazowy.

Revision ID: 0018
Revises: 0017
Create Date: 2026-11-30 21:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.add_column("supplement", sa.Column("serving_amount", sa.Float(), nullable=True))
    op.add_column("supplement", sa.Column("taken_amount", sa.Float(), nullable=True))
    op.add_column("supplement", sa.Column("amount_unit", sa.String(length=16), nullable=True))
    op.add_column("supplement", sa.Column("extras", JSON, nullable=True))
    op.add_column("supplement", sa.Column("only_on", sa.Date(), nullable=True))
    op.add_column("supplement_nutrient", sa.Column("label_amount", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("supplement_nutrient", "label_amount")
    op.drop_column("supplement", "only_on")
    op.drop_column("supplement", "extras")
    op.drop_column("supplement", "amount_unit")
    op.drop_column("supplement", "taken_amount")
    op.drop_column("supplement", "serving_amount")
