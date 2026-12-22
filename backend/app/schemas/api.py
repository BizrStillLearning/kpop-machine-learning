"""Request/response contracts for the public REST API (docs/API_SPECIFICATION.md)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SPOTIFY_DISCLAIMER = (
    "Spotify popularity is an algorithmic 0–100 indicator, not an actual stream count; "
    "changes in popularity are not stream growth."
)
YOUTUBE_DISCLAIMER = (
    "YouTube metrics are video engagement counts, not physical album sales. View counts are "
    "cumulative lifetime values, not monthly views."
)
YOUTUBE_DISABLED_NOTE = (
    "YouTube integration is disabled while the YouTube API Services compliance review is "
    "pending; no YouTube data is collected or shown."
)
RANKING_IDENTITY = "Digital Popularity / Engagement Ranking (Not Physical Sales)"


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Any = None


class ErrorResponse(BaseModel):
    error: ErrorBody


# -- health ------------------------------------------------------------------------------------
class DatabaseHealth(BaseModel):
    status: Literal["ok", "unavailable"]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    api: Literal["ok"] = "ok"
    database: DatabaseHealth
    last_successful_ingestion_at: dict[str, datetime | None] | None
    integrations: dict[str, str]
    checked_at: datetime


# -- albums ------------------------------------------------------------------------------------
class ArtistRef(BaseModel):
    id: uuid.UUID
    name: str
    artist_type: str | None = Field(
        default=None, description="MusicBrainz artist type: 'group', 'person', ... (null = unknown)"
    )


class AlbumSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    title_disambiguation: str | None = Field(
        default=None,
        description="MusicBrainz release-group disambiguation (e.g. 'Japanese version'); "
        "not part of the official title.",
    )
    artist: ArtistRef
    release_type: str | None
    release_date: date | None
    track_count: int | None
    cover_image_url: str | None
    cover_image_source: Literal["cover_art_archive", "spotify", "other"] | None = Field(
        default=None, description="Where the artwork URL comes from (derived from its host)."
    )
    spotify_url: str | None = None
    musicbrainz_url: str | None = None
    catalog_synced_at: datetime | None = None
    spotify_popularity: int | None = Field(
        description="Latest Spotify popularity (0–100 indicator, not streams); null if missing."
    )


class PaginatedAlbums(BaseModel):
    page: int
    limit: int
    total_items: int
    total_pages: int
    items: list[AlbumSummary]


class SpotifyMetrics(BaseModel):
    source: str = "Spotify Web API"
    popularity: int | None
    artist_followers: int | None
    data_status: Literal["VALID", "STALE", "EXPIRED", "UNAVAILABLE"]
    snapshot_date: date | None
    last_updated_at: datetime | None
    disclaimer: str = SPOTIFY_DISCLAIMER


class YouTubeMetrics(BaseModel):
    source: str = "YouTube Data API v3"
    integration_status: Literal["ENABLED", "DISABLED_PENDING_COMPLIANCE"]
    youtube_video_id: str | None
    view_count: int | None
    like_count: int | None
    comment_count: int | None
    data_status: Literal["VALID", "STALE", "EXPIRED", "UNAVAILABLE"]
    last_updated_at: datetime | None
    disclaimer: str = YOUTUBE_DISCLAIMER
    note: str | None = None


class SongOut(BaseModel):
    id: uuid.UUID
    track_number: int
    title: str
    duration_ms: int | None
    is_title_track: bool | None


class AlbumVideoOut(BaseModel):
    id: uuid.UUID
    youtube_video_id: str
    video_role: str
    is_primary: bool
    availability_status: str
    last_checked_at: datetime | None


class SourceIds(BaseModel):
    musicbrainz_release_group_id: str | None
    musicbrainz_release_id: str | None
    spotify_album_id: str | None


class AlbumComparisonItem(BaseModel):
    id: uuid.UUID
    title: str
    title_disambiguation: str | None = Field(
        default=None,
        description="MusicBrainz release-group disambiguation (e.g. 'Japanese version'); "
        "not part of the official title.",
    )
    artist: ArtistRef
    release_type: str | None
    release_date: date | None
    track_count: int | None
    total_duration_ms: int | None = Field(
        default=None,
        description="Sum of track durations (MusicBrainz). Null unless every track of the album "
        "has a known duration; never a partial sum.",
    )
    cover_image_url: str | None
    source_ids: SourceIds
    metadata_last_updated_at: datetime
    spotify_metrics: SpotifyMetrics
    youtube_metrics: YouTubeMetrics


class AlbumDetail(AlbumComparisonItem):
    songs: list[SongOut]
    album_videos: list[AlbumVideoOut]


class CompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    album_ids: list[uuid.UUID] = Field(min_length=2, max_length=4)

    @field_validator("album_ids")
    @classmethod
    def _unique(cls, value: list[uuid.UUID]) -> list[uuid.UUID]:
        if len(set(value)) != len(value):
            raise ValueError("album_ids must not contain duplicates")
        return value


class CompareResponse(BaseModel):
    albums: list[AlbumComparisonItem]
    generated_at: datetime


# -- rankings ----------------------------------------------------------------------------------
class RankingRunOut(BaseModel):
    id: uuid.UUID
    period_month: str
    ranking_status: Literal["mtd", "finalized"]
    ranking_definition: str
    weights_used: dict[str, float]
    normalization_method: str
    missing_data_policy: str
    config_version: str
    total_albums_evaluated: int | None
    calculated_at: datetime


class RankingItem(BaseModel):
    rank_position: int
    score_type: Literal["COMPLETE", "PARTIAL_SCORE"]
    composite_score: float
    spotify_percentile: float | None
    youtube_percentile: float | None
    effective_weights: dict[str, float]
    available_sources: list[Literal["spotify", "youtube"]]
    album: AlbumSummary


class RankingPage(BaseModel):
    page: int
    limit: int
    total_items: int
    total_pages: int
    items: list[RankingItem]


class Methodology(BaseModel):
    weights: dict[str, float] = {"spotify": 0.5, "youtube": 0.5}
    normalization: str = "Percentile Rank (higher value = higher score, 0–100)"
    missing_data_policy: str = (
        "Complete Data Default: the main ranking only contains albums with both Spotify and "
        "YouTube data. Albums with a single source appear separately as PARTIAL SCORE. "
        "Missing data is never treated as 0."
    )
    youtube_metric: str = (
        "Change in views between snapshots within the period (not cumulative views)."
    )
    spotify_metric: str = SPOTIFY_DISCLAIMER
    sources: list[str] = ["Spotify Web API", "YouTube Data API v3"]


BlockingReason = Literal[
    "RANKING_DECISIONS_PENDING",
    "SCHEDULER_JOB_DISABLED",
    "SPOTIFY_NOT_CONFIGURED",
    "NO_VALID_SPOTIFY_METRICS",
    "YOUTUBE_PENDING_COMPLIANCE",
    "NO_COMPLETE_DATA",
    "NOT_CALCULATED",
]


class RankingDataReadiness(BaseModel):
    """Counts from the database for the requested period; explains why a ranking is empty."""

    albums_total: int
    albums_spotify_linked: int
    albums_with_valid_spotify: int = Field(description="VALID Spotify popularity in the period.")
    albums_with_youtube_metrics: int = Field(description="Stored YouTube views in the period.")
    albums_with_both_sources: int
    albums_with_one_source: int
    albums_with_primary_video: int
    ranking_runs_total: int
    latest_available_period: str | None = Field(
        description="Most recent month with a stored ranking run (any month)."
    )
    spotify_configured: bool
    last_spotify_snapshot_at: datetime | None
    scheduler_job_enabled: bool = Field(
        description="Whether monthly_ranking is listed in SCHEDULER_ENABLED_JOBS."
    )
    blocking_reasons: list[BlockingReason]


class RankingAvailability(BaseModel):
    youtube_integration: Literal["ENABLED", "DISABLED_PENDING_COMPLIANCE"]
    ranking_engine: Literal["READY", "BLOCKED_PENDING_DECISIONS"]
    pending_decisions: list[str]
    notes: list[str]
    data_readiness: RankingDataReadiness | None = None


class MonthlyRankingResponse(BaseModel):
    ranking_identity: str = RANKING_IDENTITY
    period_month: str
    ranking_run: RankingRunOut | None
    methodology: Methodology = Methodology()
    availability: RankingAvailability
    main_ranking: RankingPage
    partial_ranking: RankingPage | None


# -- groups (K-pop catalog) --------------------------------------------------------------------
GENERATION_NOTE = (
    "Generation is an industry convention, not an official classification. It is derived from "
    "the debut year recorded in MusicBrainz: Gen 3 = 2012–2017, Gen 4 = 2018–2022, "
    "Gen 5 = 2023 onward."
)
CATALOG_SOURCE_NOTE = (
    "Catalog data comes from MusicBrainz (community-maintained, CC0). Fields that MusicBrainz "
    "does not hold are null. Coverage is limited to groups tagged 'k-pop' there; the catalog is "
    "not guaranteed to be complete."
)
YOUTUBE_CHANNEL_NOTE = (
    "The channel link comes from a MusicBrainz URL relation (editor-curated). It has not been "
    "verified by YouTube as an official artist channel."
)

Generation = Literal["gen3", "gen4", "gen5"]
GroupCategoryOut = Literal["boy_group", "girl_group", "coed_group"]
# disbanded: MusicBrainz records an end of the group. no_end_recorded: MusicBrainz records no end
# (the group may be active or on hiatus; MusicBrainz does not model hiatus). unknown: no data.
GroupStatusOut = Literal["disbanded", "no_end_recorded", "unknown"]
# SOURCE_REPORTED: stated by the source (MusicBrainz, community-maintained), not checked against
# official agency/artist sources. INFERRED: derived by this app. MISSING: no value.
# No catalog field is officially verified yet, so there is no "VERIFIED" value.
Verification = Literal["SOURCE_REPORTED", "INFERRED", "MISSING"]
METADATA_NOTE = (
    "No catalog field has been verified against official agency or artist sources. "
    "SOURCE_REPORTED = as recorded in MusicBrainz; INFERRED = derived by this app."
)


class FieldProvenance(BaseModel):
    verification: Verification
    source: str | None = Field(description="e.g. musicbrainz_life_span, musicbrainz_tag")


class LabelRelationOut(BaseModel):
    name: str = Field(description="Label name as recorded in MusicBrainz.")
    musicbrainz_label_id: str
    musicbrainz_url: str
    relation_type: str = Field(description="MusicBrainz relation, e.g. 'recording contract'.")
    begin: str | None
    end: str | None
    relation_status: Literal["current", "former"]


class GroupSummary(BaseModel):
    id: uuid.UUID
    name: str
    aliases: list[str]
    generation: Generation | None
    group_category: GroupCategoryOut | None = Field(
        description="From MusicBrainz disambiguation text, else agreeing community tags."
    )
    debut_year: int | None
    country: str | None
    current_labels: list[str] = Field(
        default_factory=list,
        description=(
            "Labels with a current MusicBrainz 'recording contract' (alphabetical). A recording "
            "label is not necessarily the management agency."
        ),
    )
    status: GroupStatusOut
    provenance: dict[str, FieldProvenance] = Field(default_factory=dict)
    image_url: str | None
    current_member_count: int
    spotify_artist_id: str | None
    youtube_channel_id: str | None
    latest_album_cover_url: str | None = Field(
        default=None, description="Cover of this group's most recent album with artwork."
    )


class PaginatedGroups(BaseModel):
    page: int
    limit: int
    total_items: int
    total_pages: int
    items: list[GroupSummary]
    generation_note: str = GENERATION_NOTE
    source_note: str = CATALOG_SOURCE_NOTE
    metadata_note: str = METADATA_NOTE


class GroupMember(BaseModel):
    artist_id: uuid.UUID
    name: str = Field(description="Name as recorded in MusicBrainz (usually the stage name).")
    musicbrainz_id: str | None
    begin: str | None
    end: str | None
    membership_status: Literal["current", "former"]
    attributes: list[str]


class SpotifyArtistLink(BaseModel):
    artist_id: str
    url: str
    image_url: str | None
    synced_at: datetime | None


class YouTubeChannelLink(BaseModel):
    channel_id: str
    url: str
    source: Literal["musicbrainz_url_relation"] = "musicbrainz_url_relation"
    verification: Literal["MUSICBRAINZ_LINKED"] = "MUSICBRAINZ_LINKED"
    note: str = YOUTUBE_CHANNEL_NOTE


class GroupSources(BaseModel):
    catalog: Literal["musicbrainz"] = "musicbrainz"
    musicbrainz_url: str | None
    official_url: str | None
    catalog_synced_at: datetime | None


class GroupDetail(GroupSummary):
    disambiguation: str | None
    debut_date: date | None
    members: list[GroupMember]
    label_relations: list[LabelRelationOut] = Field(default_factory=list)
    album_count: int
    spotify: SpotifyArtistLink | None
    youtube: YouTubeChannelLink | None
    sources: GroupSources
    updated_at: datetime
    generation_note: str = GENERATION_NOTE
    source_note: str = CATALOG_SOURCE_NOTE
    metadata_note: str = METADATA_NOTE


class YouTubeVideoOut(BaseModel):
    video_id: str
    title: str | None
    published_at: str | None
    thumbnail_url: str | None
    url: str
    view_count: int | None
    like_count: int | None
    comment_count: int | None


class GroupYouTubeResponse(BaseModel):
    status: Literal[
        "DISABLED_PENDING_COMPLIANCE",
        "NOT_CONFIGURED",
        "NO_CHANNEL",
        "CHANNEL_NOT_FOUND",
        "QUOTA_EXCEEDED",
        "UNAVAILABLE",
        "OK",
    ]
    channel: YouTubeChannelLink | None
    channel_title: str | None = None
    videos: list[YouTubeVideoOut] = Field(default_factory=list)
    videos_note: str = (
        "Latest uploads of the linked channel. Not every upload is an official music video. "
        "Counts are cumulative lifetime values shown live from the YouTube Data API; they are "
        "not stored, scored or ranked."
    )
    fetched_at: datetime | None = None
    cached_until: datetime | None = None
    disclaimer: str = YOUTUBE_DISCLAIMER
    attribution: str = "Data from YouTube Data API v3"


# -- integrations ------------------------------------------------------------------------------
class IntegrationState(BaseModel):
    status: str
    configured: bool
    last_successful_sync_at: datetime | None
    notes: list[str] = Field(default_factory=list)


class CatalogCoverage(BaseModel):
    groups: int
    groups_by_generation: dict[str, int]
    groups_by_category: dict[str, int]
    members: int
    groups_with_spotify_id: int
    groups_with_youtube_channel: int
    albums: int
    albums_with_spotify_id: int


class IntegrationStatusResponse(BaseModel):
    musicbrainz: IntegrationState
    spotify: IntegrationState
    youtube: IntegrationState
    apple_music: IntegrationState
    youtube_quota: dict[str, Any] | None
    catalog: CatalogCoverage
    sync_endpoint_enabled: bool
    pending: list[str]
    checked_at: datetime


class SyncJobAccepted(BaseModel):
    job: str
    status: Literal["accepted"] = "accepted"
    note: str = "The job runs in the background; check GET /api/v1/integrations/status."
