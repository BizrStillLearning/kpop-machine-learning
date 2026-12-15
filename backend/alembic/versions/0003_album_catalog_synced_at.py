"""album catalog sync timestamp

Additive only: one nullable column on `albums`. No existing data is changed.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-14 22:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "albums", sa.Column("catalog_synced_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("albums", "catalog_synced_at")
