"""ORM models for the nine active Stage 1–2 entities (see docs/DATABASE_SCHEMA.md).

Migration 0002 adds catalog columns on `artists` and `artist_memberships`.
`model_versions` and `predictions` are intentionally absent: Stage 4 reads the model version from
the artifact's metadata.json and does not store predictions (docs/DATABASE_SCHEMA.md §3).
Every CHECK/UNIQUE/INDEX here is mirrored in alembic/versions/0001_initial_schema.py and 0002.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import CHAR, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.db.enums import (
    AvailabilityStatus,
    ChartSource,
    DataStatus,
    GroupCategory,
    IngestionSource,
    IngestionStatus,
    Platform,
    RankingStatus,
    ScoreType,
    VideoRole,
    sql_in,
)

NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

UUID_PK_DEFAULT = text("gen_random_uuid()")


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=UUID_PK_DEFAULT)


def _created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


# --------------------------------------------------------------------------------------------
# Canonical catalog
# --------------------------------------------------------------------------------------------
class Artist(Base):
    __tablename__ = "artists"

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    artist_type: Mapped[str | None] = mapped_column(String(50))
    agency_name: Mapped[str | None] = mapped_column(String(255))
    debut_date: Mapped[date | None] = mapped_column(Date)
    musicbrainz_id: Mapped[str | None] = mapped_column(String(36), unique=True)
    spotify_artist_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    # -- catalog fields (migration 0002). All sourced from MusicBrainz unless noted; NULL = unknown.
    aliases: Mapped[list[str] | None] = mapped_column(JSONB)
    disambiguation: Mapped[str | None] = mapped_column(Text)
    country: Mapped[str | None] = mapped_column(CHAR(2))
    # Year of the MusicBrainz life-span begin (formation/debut as recorded there; may be partial).
    debut_year: Mapped[int | None] = mapped_column(SmallInteger)
    ended: Mapped[bool | None] = mapped_column(Boolean)
    # Parsed from the MusicBrainz disambiguation text only ("girl group", "boy group", ...).
    group_category: Mapped[str | None] = mapped_column(String(20))
    # Where group_category came from (migration 0004): "musicbrainz_disambiguation" or
    # "musicbrainz_tag" (community tag). NULL when group_category is NULL.
    group_category_source: Mapped[str | None] = mapped_column(String(32))
    official_url: Mapped[str | None] = mapped_column(Text)
    # From the MusicBrainz "youtube" URL relation (editor-curated official channel link).
    # Not unique: sub-units often share their parent group's channel.
    youtube_channel_id: Mapped[str | None] = mapped_column(String(24), index=True)
    image_url: Mapped[str | None] = mapped_column(Text)  # Spotify artist image
    catalog_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    spotify_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint("btrim(name) <> ''", name="name_not_blank"),
        CheckConstraint(
            f"group_category IS NULL OR group_category IN ({sql_in(GroupCategory)})",
            name="group_category",
        ),
        CheckConstraint(
            "youtube_channel_id IS NULL OR youtube_channel_id ~ '^UC[A-Za-z0-9_-]{22}$'",
            name="youtube_channel_id_format",
        ),
    )


class ArtistLabelRelation(Base):
    """Artist-to-label relation as recorded in MusicBrainz (migration 0004).

    MusicBrainz records label contracts ("recording contract", ...), which are not necessarily
    the management agency. Former contracts are kept (`ended`), so current and former labels are
    distinguishable. The importer replaces an artist's rows on every sync.
    """

    __tablename__ = "artist_label_relations"

    id: Mapped[uuid.UUID] = _uuid_pk()
    artist_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("artists.id", ondelete="CASCADE"), nullable=False
    )
    label_mbid: Mapped[str] = mapped_column(String(36), nullable=False)
    label_name: Mapped[str] = mapped_column(String(255), nullable=False)
    relation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    begin: Mapped[str | None] = mapped_column(String(10))  # partial MB date
    end: Mapped[str | None] = mapped_column(String(10))
    ended: Mapped[bool] = mapped_column(Boolean, nullable=False)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (Index("ix_artist_label_relations_artist_id", "artist_id"),)


class ArtistMembership(Base):
    """Group membership from MusicBrainz "member of band" relations (migration 0002).

    One row per membership period; the importer replaces a group's rows on every sync.
    """

    __tablename__ = "artist_memberships"

    id: Mapped[uuid.UUID] = _uuid_pk()
    group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("artists.id", ondelete="CASCADE"), nullable=False
    )
    member_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("artists.id", ondelete="CASCADE"), nullable=False
    )
    begin: Mapped[str | None] = mapped_column(String(10))  # partial MB date: YYYY[-MM[-DD]]
    end: Mapped[str | None] = mapped_column(String(10))
    ended: Mapped[bool] = mapped_column(Boolean, nullable=False)
    attributes: Mapped[list[str] | None] = mapped_column(JSONB)  # e.g. ["original", "vocals"]
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("group_id <> member_id", name="not_self"),
        Index("ix_artist_memberships_group_id", "group_id"),
        Index("ix_artist_memberships_member_id", "member_id"),
    )


class Album(Base):
    __tablename__ = "albums"

    id: Mapped[uuid.UUID] = _uuid_pk()
    artist_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("artists.id", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    release_type: Mapped[str | None] = mapped_column(String(50))
    release_date: Mapped[date | None] = mapped_column(Date)
    track_count: Mapped[int | None] = mapped_column(Integer)
    version_count: Mapped[int | None] = mapped_column(Integer)
    cover_image_url: Mapped[str | None] = mapped_column(Text)
    # Stable dedup key (album = MusicBrainz release group); added with owner approval, see docs.
    musicbrainz_release_group_id: Mapped[str | None] = mapped_column(String(36), unique=True)
    # Representative MusicBrainz release chosen deterministically inside the release group.
    musicbrainz_release_id: Mapped[str | None] = mapped_column(String(36), unique=True)
    spotify_album_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    # Apple Music catalog album id (migration 0005). Linked only by exact UPC match with
    # `barcode`, never by title.
    apple_music_album_id: Mapped[str | None] = mapped_column(String(32), unique=True)
    # Barcode (UPC/EAN) of the representative MusicBrainz release (migration 0002). Used only to
    # link a Spotify album by exact `external_ids.upc` match — never by title.
    barcode: Mapped[str | None] = mapped_column(String(20))
    # Last successful MusicBrainz album-catalog sync of this album (migration 0003).
    catalog_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # MusicBrainz release-group disambiguation, e.g. "Japanese version" (migration 0004). It tells
    # apart distinct release groups that share an official title; never part of the title itself.
    title_disambiguation: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint("btrim(title) <> ''", name="title_not_blank"),
        CheckConstraint("track_count IS NULL OR track_count >= 0", name="track_count_non_negative"),
        CheckConstraint(
            "version_count IS NULL OR version_count >= 1", name="version_count_positive"
        ),
        Index("idx_albums_release_date", text("release_date DESC")),
        Index("ix_albums_artist_id", "artist_id"),
    )


class Song(Base):
    __tablename__ = "songs"

    id: Mapped[uuid.UUID] = _uuid_pk()
    album_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("albums.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    # Absolute position across all media of the representative release (1-based).
    track_number: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    # NULL = unknown (MusicBrainz does not mark title tracks); never guessed.
    is_title_track: Mapped[bool | None] = mapped_column(Boolean)
    musicbrainz_recording_id: Mapped[str | None] = mapped_column(String(36))
    spotify_track_id: Mapped[str | None] = mapped_column(String(64), unique=True)

    __table_args__ = (
        UniqueConstraint("album_id", "track_number"),
        CheckConstraint("track_number >= 1", name="track_number_positive"),
        CheckConstraint("duration_ms IS NULL OR duration_ms > 0", name="duration_positive"),
        CheckConstraint("btrim(title) <> ''", name="title_not_blank"),
    )


class AlbumVideo(Base):
    __tablename__ = "album_videos"

    id: Mapped[uuid.UUID] = _uuid_pk()
    album_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("albums.id", ondelete="CASCADE"), nullable=False
    )
    song_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("songs.id", ondelete="SET NULL")
    )
    youtube_video_id: Mapped[str] = mapped_column(String(11), nullable=False, unique=True)
    video_role: Mapped[str] = mapped_column(String(20), nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    availability_status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text(f"'{AvailabilityStatus.ACTIVE.value}'")
    )
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created_at()

    __table_args__ = (
        # Target of the composite FK from external_platform_metrics (keeps album_id consistent).
        UniqueConstraint("id", "album_id"),
        CheckConstraint(f"video_role IN ({sql_in(VideoRole)})", name="video_role"),
        CheckConstraint(
            f"availability_status IN ({sql_in(AvailabilityStatus)})", name="availability_status"
        ),
        CheckConstraint("youtube_video_id ~ '^[A-Za-z0-9_-]{11}$'", name="youtube_video_id_format"),
        Index(
            "idx_album_videos_primary",
            "album_id",
            unique=True,
            postgresql_where=text("is_primary = TRUE"),
        ),
    )


# --------------------------------------------------------------------------------------------
# Provenance & observations
# --------------------------------------------------------------------------------------------
class IngestionRun(Base):
    __tablename__ = "ingestion_runs"

    id: Mapped[uuid.UUID] = _uuid_pk()
    source_name: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    records_processed: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    error_summary: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(f"source_name IN ({sql_in(IngestionSource)})", name="source_name"),
        CheckConstraint(f"status IN ({sql_in(IngestionStatus)})", name="status"),
        CheckConstraint("records_processed >= 0", name="records_processed_non_negative"),
        CheckConstraint(
            "finished_at IS NULL OR finished_at >= started_at", name="finished_after_started"
        ),
        CheckConstraint(
            "(status = 'running') = (finished_at IS NULL)", name="finished_iff_not_running"
        ),
        Index("ix_ingestion_runs_source_status_finished", "source_name", "status", "finished_at"),
    )


class ChartEntry(Base):
    """One album position in an external chart on one snapshot date (migration 0005).

    Charts are a popularity order published by the platform, NOT stream counts. Each
    (platform, storefront, chart_type, chart, snapshot_date) is replaced as a whole on re-run, so
    ingestion is idempotent per day while earlier days stay as history.
    """

    __tablename__ = "chart_entries"

    id: Mapped[uuid.UUID] = _uuid_pk()
    ingestion_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ingestion_runs.id", ondelete="RESTRICT"), nullable=False
    )
    platform: Mapped[str] = mapped_column(String(20), nullable=False)
    storefront: Mapped[str] = mapped_column(String(2), nullable=False)  # ISO 3166 alpha-2
    chart_type: Mapped[str] = mapped_column(String(20), nullable=False)
    chart: Mapped[str] = mapped_column(String(64), nullable=False)
    chart_name: Mapped[str | None] = mapped_column(String(255))
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    external_album_id: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    artist_name: Mapped[str] = mapped_column(String(500), nullable=False)
    release_date: Mapped[date | None] = mapped_column(Date)  # NULL for year-only dates
    artwork_url: Mapped[str | None] = mapped_column(Text)
    upc: Mapped[str | None] = mapped_column(String(20))
    album_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("albums.id", ondelete="SET NULL")
    )
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("platform IN ('apple_music')", name="platform"),
        CheckConstraint("position >= 1", name="position_positive"),
        UniqueConstraint(
            "platform",
            "storefront",
            "chart_type",
            "chart",
            "snapshot_date",
            "position",
            name="uq_chart_entries_position",
        ),
        Index("ix_chart_entries_album_id", "album_id"),
        Index("ix_chart_entries_storefront_snapshot", "storefront", "snapshot_date"),
    )


class ExternalPlatformMetric(Base):
    __tablename__ = "external_platform_metrics"

    id: Mapped[uuid.UUID] = _uuid_pk()
    album_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("albums.id", ondelete="CASCADE"), nullable=False
    )
    album_video_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    ingestion_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ingestion_runs.id", ondelete="RESTRICT"), nullable=False
    )
    platform: Mapped[str] = mapped_column(String(20), nullable=False)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False)
    data_status: Mapped[str] = mapped_column(String(20), nullable=False)
    spotify_popularity: Mapped[int | None] = mapped_column(Integer)
    spotify_artist_followers: Mapped[int | None] = mapped_column(BigInteger)
    youtube_view_count: Mapped[int | None] = mapped_column(BigInteger)
    youtube_like_count: Mapped[int | None] = mapped_column(BigInteger)
    youtube_comment_count: Mapped[int | None] = mapped_column(BigInteger)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        ForeignKeyConstraint(
            ["album_video_id", "album_id"],
            ["album_videos.id", "album_videos.album_id"],
            ondelete="CASCADE",
            name="fk_external_platform_metrics_album_video",
        ),
        CheckConstraint(f"platform IN ({sql_in(Platform)})", name="platform"),
        CheckConstraint(f"data_status IN ({sql_in(DataStatus)})", name="data_status"),
        CheckConstraint(
            "spotify_popularity IS NULL OR spotify_popularity BETWEEN 0 AND 100",
            name="spotify_popularity_range",
        ),
        CheckConstraint(
            "(spotify_artist_followers IS NULL OR spotify_artist_followers >= 0)"
            " AND (youtube_view_count IS NULL OR youtube_view_count >= 0)"
            " AND (youtube_like_count IS NULL OR youtube_like_count >= 0)"
            " AND (youtube_comment_count IS NULL OR youtube_comment_count >= 0)",
            name="counts_non_negative",
        ),
        # Platform-specific shape: Spotify rows carry no video / expiry / YouTube values and
        # YouTube rows must reference a curated video and carry a retention deadline.
        CheckConstraint(
            "(platform = 'spotify' AND album_video_id IS NULL AND expires_at IS NULL"
            "  AND youtube_view_count IS NULL AND youtube_like_count IS NULL"
            "  AND youtube_comment_count IS NULL)"
            " OR "
            "(platform = 'youtube' AND album_video_id IS NOT NULL AND expires_at IS NOT NULL"
            "  AND spotify_popularity IS NULL AND spotify_artist_followers IS NULL)",
            name="platform_shape",
        ),
        CheckConstraint(
            "expires_at IS NULL OR (expires_at > fetched_at"
            " AND expires_at <= fetched_at + INTERVAL '30 days')",
            name="youtube_retention_window",
        ),
        # One snapshot per album (Spotify) / per curated video (YouTube) per day => idempotent.
        Index(
            "uq_ext_metrics_spotify_daily",
            "album_id",
            "snapshot_date",
            unique=True,
            postgresql_where=text("platform = 'spotify'"),
        ),
        Index(
            "uq_ext_metrics_youtube_daily",
            "album_video_id",
            "snapshot_date",
            unique=True,
            postgresql_where=text("platform = 'youtube'"),
        ),
        Index("idx_ext_metrics_lookup", "album_id", "platform", text("snapshot_date DESC")),
        Index(
            "idx_ext_metrics_yt_expiry",
            "expires_at",
            postgresql_where=text("platform = 'youtube'"),
        ),
        Index("ix_external_platform_metrics_ingestion_run_id", "ingestion_run_id"),
    )


class SalesObservation(Base):
    """Stage 3 research-only table. Not used by Stage 2 ranking; no ingestion in Stage 1."""

    __tablename__ = "sales_observations"

    id: Mapped[uuid.UUID] = _uuid_pk()
    album_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("albums.id", ondelete="RESTRICT"), nullable=False
    )
    ingestion_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ingestion_runs.id", ondelete="RESTRICT")
    )
    chart_source: Mapped[str] = mapped_column(String(20), nullable=False)
    granularity: Mapped[str] = mapped_column(String(30), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    sales_count: Mapped[int] = mapped_column(BigInteger, nullable=False)
    is_cumulative: Mapped[bool] = mapped_column(Boolean, nullable=False)
    data_origin: Mapped[str] = mapped_column(String(100), nullable=False)
    license_reference: Mapped[str] = mapped_column(Text, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("album_id", "chart_source", "granularity", "period_start", "period_end"),
        CheckConstraint(f"chart_source IN ({sql_in(ChartSource)})", name="chart_source"),
        CheckConstraint("period_end >= period_start", name="period_order"),
        CheckConstraint("sales_count >= 0", name="sales_count_non_negative"),
        CheckConstraint("btrim(license_reference) <> ''", name="license_reference_not_blank"),
    )


# --------------------------------------------------------------------------------------------
# Ranking storage (tables only; the ranking engine is Stage 2)
# --------------------------------------------------------------------------------------------
class RankingRun(Base):
    __tablename__ = "ranking_runs"

    id: Mapped[uuid.UUID] = _uuid_pk()
    period_month: Mapped[str] = mapped_column(CHAR(7), nullable=False)
    ranking_status: Mapped[str] = mapped_column(String(20), nullable=False)
    ranking_definition: Mapped[str] = mapped_column(String(50), nullable=False)
    weights_used: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    normalization_method: Mapped[str] = mapped_column(String(50), nullable=False)
    missing_data_policy: Mapped[str] = mapped_column(String(50), nullable=False)
    config_version: Mapped[str] = mapped_column(String(50), nullable=False)
    total_albums_evaluated: Mapped[int | None] = mapped_column(Integer)
    is_latest: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("period_month ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'", name="period_month_format"),
        CheckConstraint(f"ranking_status IN ({sql_in(RankingStatus)})", name="ranking_status"),
        CheckConstraint(
            "total_albums_evaluated IS NULL OR total_albums_evaluated >= 0",
            name="total_albums_non_negative",
        ),
        CheckConstraint("jsonb_typeof(weights_used) = 'object'", name="weights_is_object"),
        # At most one "latest" run per (month, status).
        Index(
            "idx_ranking_runs_active",
            "period_month",
            "ranking_status",
            unique=True,
            postgresql_where=text("is_latest = TRUE"),
        ),
    )


class MonthlyRanking(Base):
    __tablename__ = "monthly_rankings"

    id: Mapped[uuid.UUID] = _uuid_pk()
    ranking_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ranking_runs.id", ondelete="CASCADE"), nullable=False
    )
    album_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("albums.id", ondelete="RESTRICT"), nullable=False
    )
    composite_score: Mapped[Decimal] = mapped_column(Numeric(7, 4), nullable=False)
    rank_position: Mapped[int] = mapped_column(Integer, nullable=False)
    score_type: Mapped[str] = mapped_column(String(20), nullable=False)
    spotify_percentile: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    youtube_percentile: Mapped[Decimal | None] = mapped_column(Numeric(7, 4))
    effective_weights: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = _created_at()

    __table_args__ = (
        UniqueConstraint("ranking_run_id", "album_id"),
        CheckConstraint(f"score_type IN ({sql_in(ScoreType)})", name="score_type"),
        CheckConstraint("rank_position >= 1", name="rank_position_positive"),
        CheckConstraint("composite_score BETWEEN 0 AND 100", name="composite_score_range"),
        CheckConstraint(
            "(spotify_percentile IS NULL OR spotify_percentile BETWEEN 0 AND 100)"
            " AND (youtube_percentile IS NULL OR youtube_percentile BETWEEN 0 AND 100)",
            name="percentile_range",
        ),
        # Complete Data Default (CONFIRMED): COMPLETE needs both sources; PARTIAL_SCORE exactly one.
        CheckConstraint(
            "(score_type = 'COMPLETE' AND spotify_percentile IS NOT NULL"
            "  AND youtube_percentile IS NOT NULL)"
            " OR "
            "(score_type = 'PARTIAL_SCORE'"
            "  AND (spotify_percentile IS NULL) <> (youtube_percentile IS NULL))",
            name="complete_data_policy",
        ),
        CheckConstraint(
            "jsonb_typeof(effective_weights) = 'object'", name="effective_weights_is_object"
        ),
        Index("idx_monthly_rankings_run", "ranking_run_id", "score_type", "rank_position"),
        Index("ix_monthly_rankings_album_id", "album_id"),
    )


ACTIVE_TABLES = (
    "artists",
    "albums",
    "songs",
    "album_videos",
    "ingestion_runs",
    "external_platform_metrics",
    "sales_observations",
    "ranking_runs",
    "monthly_rankings",
    "artist_memberships",
    "artist_label_relations",
    "chart_entries",
)
