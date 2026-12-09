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


class AlbumSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    artist: ArtistRef
    release_type: str | None
    release_date: date | None
    track_count: int | None
    cover_image_url: str | None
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
    artist: ArtistRef
    release_type: str | None
    release_date: date | None
    track_count: int | None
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


class RankingAvailability(BaseModel):
    youtube_integration: Literal["ENABLED", "DISABLED_PENDING_COMPLIANCE"]
    ranking_engine: Literal["READY", "BLOCKED_PENDING_DECISIONS"]
    pending_decisions: list[str]
    notes: list[str]


class MonthlyRankingResponse(BaseModel):
    ranking_identity: str = RANKING_IDENTITY
    period_month: str
    ranking_run: RankingRunOut | None
    methodology: Methodology = Methodology()
    availability: RankingAvailability
    main_ranking: RankingPage
    partial_ranking: RankingPage | None
