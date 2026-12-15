"""metadata provenance: label relations, category source, album title disambiguation

Additive only. No existing data is changed or deleted:
- `artist_label_relations`: every MusicBrainz artist-label relation (current and former), so the
  UI no longer presents one "recording contract" label as the group's agency.
- `artists.group_category_source`: where the boy/girl/co-ed classification came from.
- `albums.title_disambiguation`: MusicBrainz release-group disambiguation ("Japanese version"),
  which distinguishes release groups that share an official title.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-15 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "artist_label_relations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("artist_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("label_mbid", sa.String(length=36), nullable=False),
        sa.Column("label_name", sa.String(length=255), nullable=False),
        sa.Column("relation_type", sa.String(length=64), nullable=False),
        sa.Column("begin", sa.String(length=10), nullable=True),
        sa.Column("end", sa.String(length=10), nullable=True),
        sa.Column("ended", sa.Boolean(), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("synced_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["artist_id"],
            ["artists.id"],
            name=op.f("fk_artist_label_relations_artist_id_artists"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_artist_label_relations")),
    )
    op.create_index("ix_artist_label_relations_artist_id", "artist_label_relations", ["artist_id"])
    op.add_column("artists", sa.Column("group_category_source", sa.String(32), nullable=True))
    op.add_column("albums", sa.Column("title_disambiguation", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("albums", "title_disambiguation")
    op.drop_column("artists", "group_category_source")
    op.drop_index("ix_artist_label_relations_artist_id", table_name="artist_label_relations")
    op.drop_table("artist_label_relations")
