"""Imię i nazwisko na koncie (menu pokazuje je zamiast e-maila).

Kolumna jest opcjonalna: istniejące konta mają NULL, a menu dalej pokazuje e-mail.

Revision ID: 0030
Revises: 0029
Create Date: 2026-12-26 17:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0030"
down_revision: str | None = "0029"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("app_user", sa.Column("name", sa.String(length=60), nullable=True))


def downgrade() -> None:
    op.drop_column("app_user", "name")
