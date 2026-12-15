"""Allowed values for constrained columns. Mirrors the CHECK constraints in the migration."""

from __future__ import annotations

from enum import StrEnum


class Platform(StrEnum):
    SPOTIFY = "spotify"
    YOUTUBE = "youtube"


class DataStatus(StrEnum):
    VALID = "VALID"
    STALE = "STALE"
    EXPIRED = "EXPIRED"
    UNAVAILABLE = "UNAVAILABLE"


class VideoRole(StrEnum):
    TITLE_MV = "title_mv"
    PERFORMANCE = "performance"
    AUDIO = "audio"
    TEASER = "teaser"
    OTHER = "other"


class AvailabilityStatus(StrEnum):
    ACTIVE = "active"
    UNAVAILABLE = "unavailable"
    DELETED = "deleted"
    PRIVATE = "private"


class IngestionSource(StrEnum):
    MUSICBRAINZ = "musicbrainz"
    SPOTIFY = "spotify"
    YOUTUBE = "youtube"
    APPLE_MUSIC = "apple_music"


class IngestionStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    PARTIAL = "partial"  # finished, but some records failed
    FAILED = "failed"


class RankingStatus(StrEnum):
    MTD = "mtd"
    FINALIZED = "finalized"


class ScoreType(StrEnum):
    COMPLETE = "COMPLETE"
    PARTIAL_SCORE = "PARTIAL_SCORE"


class GroupCategory(StrEnum):
    BOY_GROUP = "boy_group"
    GIRL_GROUP = "girl_group"
    COED_GROUP = "coed_group"


class ChartSource(StrEnum):
    HANTEO = "hanteo"
    CIRCLE = "circle"


def sql_in(enum: type[StrEnum]) -> str:
    """Render the allowed values as a SQL IN-list for CHECK constraints."""
    return ", ".join(f"'{member.value}'" for member in enum)
