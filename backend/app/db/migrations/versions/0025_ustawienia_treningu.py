"""Ustawienia treningu: jedna siłownia albo różne siłownie (18.12.2026).

Wybór siłowni w sesji jest opcjonalny (Profil → „Trening”). Dotychczasowy użytkownik, który
ma w dzienniku co najmniej dwie różne siłownie, dostaje „Różne siłownie”, żeby funkcja nie
zniknęła po aktualizacji; pozostali „Jedna siłownia”. Zapisane siłownie zostają w dzienniku.

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-18 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0025"
down_revision: str | None = "0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _normalized(name: object) -> str:
    """Jak `core.season.normalize_gym`: bez wielkości liter i nadmiarowych spacji."""
    return " ".join(str(name or "").split()).lower()


def upgrade() -> None:
    settings = op.create_table(
        "training_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("track_gym", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    log = sa.table("session_log", sa.column("gym", sa.String))
    names = op.get_bind().execute(sa.select(log.c.gym).where(log.c.gym.is_not(None))).scalars()
    gyms = {n for n in (_normalized(name) for name in names) if n}
    op.bulk_insert(settings, [{"id": 1, "track_gym": len(gyms) >= 2}])


def downgrade() -> None:
    op.drop_table("training_settings")
