"""Integration and catalog coverage status. Reports only booleans and counts — no credentials."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import Album, Artist, ArtistMembership
from app.ingestion.runs import last_successful_ingestion
from app.integrations.youtube import INTEGRATION_STATUS
from app.schemas.api import CatalogCoverage, IntegrationState, IntegrationStatusResponse
from app.services.groups import GENERATION_YEARS, _generation_filter, group_base_filter
from app.services.youtube_live import quota_snapshot

PENDING = [
    "YouTube API Data display/storage: YOUTUBE_COMPLIANCE_APPROVED needs the owner's written "
    "decision after the YouTube API Services policy review.",
    "YouTube statistics snapshots (youtube_snapshot job): BLOCKED, no storage pipeline.",
    "Spotify popularity/followers: removed from the Web API (Feb 2026); stored as NULL.",
    "Spotify storage (spotify_catalog_sync, spotify_snapshot): BLOCKED until the owner reviews "
    "Spotify Developer Terms IV.3.1.1.",
    "Apple Music chart in the ranking: weight, normalization and storefront handling PENDING.",
    "Member legal names and positions: not available from the MusicBrainz relations used.",
]


def _count(session: Session, stmt) -> int:  # type: ignore[no-untyped-def]
    return int(session.execute(stmt).scalar_one())


def catalog_coverage(session: Session) -> CatalogCoverage:
    groups = select(func.count()).select_from(Artist).where(group_base_filter())
    by_gen = {
        gen: _count(session, groups.where(_generation_filter(gen))) for gen in GENERATION_YEARS
    }
    by_cat = {
        (cat or "unknown"): n
        for cat, n in session.execute(
            select(Artist.group_category, func.count())
            .where(group_base_filter())
            .group_by(Artist.group_category)
        ).all()
    }
    return CatalogCoverage(
        groups=_count(session, groups),
        groups_by_generation=by_gen,
        groups_by_category=by_cat,
        members=_count(session, select(func.count(func.distinct(ArtistMembership.member_id)))),
        groups_with_spotify_id=_count(session, groups.where(Artist.spotify_artist_id.is_not(None))),
        groups_with_youtube_channel=_count(
            session, groups.where(Artist.youtube_channel_id.is_not(None))
        ),
        albums=_count(session, select(func.count()).select_from(Album)),
        albums_with_spotify_id=_count(
            session,
            select(func.count()).select_from(Album).where(Album.spotify_album_id.is_not(None)),
        ),
    )


def spotify_credential_status(settings: Settings, last_success: datetime | None) -> str:
    """MISSING / INVALID / UNVERIFIED / CONFIGURED. Never calls Spotify: CONFIGURED needs a
    successful Spotify ingestion run (an actual authentication), not just non-empty settings."""
    if not settings.spotify_configured:
        return "MISSING"
    if settings.spotify_client_id == settings.spotify_client_secret.get_secret_value():
        return "INVALID"  # Spotify answers 400 invalid_client for this configuration
    return "CONFIGURED" if last_success else "UNVERIFIED"


def integration_status(session: Session, settings: Settings) -> IntegrationStatusResponse:
    last = last_successful_ingestion(session)
    yt_key = bool(settings.youtube_api_key.get_secret_value())
    if not settings.youtube_compliance_approved:
        yt_status = INTEGRATION_STATUS
    else:
        yt_status = "ENABLED" if yt_key else "NOT_CONFIGURED"
    return IntegrationStatusResponse(
        musicbrainz=IntegrationState(
            status="CONFIGURED" if settings.musicbrainz_user_agent else "NOT_CONFIGURED",
            configured=bool(settings.musicbrainz_user_agent),
            last_successful_sync_at=last.get("musicbrainz"),
        ),
        spotify=IntegrationState(
            status=spotify_credential_status(settings, last.get("spotify")),
            configured=settings.spotify_configured,
            last_successful_sync_at=last.get("spotify"),
            notes=[
                "Popularity and followers were removed from the Web API (Feb 2026); no Spotify "
                "metric is available for comparison or ranking.",
                "Jobs that store Spotify API data are BLOCKED pending review of Spotify Developer "
                "Terms IV.3.1.1.",
            ],
        ),
        youtube=IntegrationState(
            status=yt_status,
            configured=yt_key,
            last_successful_sync_at=None,  # nothing from YouTube is persisted
            notes=["Live read-through only; statistics are never stored or scored."],
        ),
        apple_music=IntegrationState(
            status="CONFIGURED" if settings.apple_music_configured else "NOT_CONFIGURED",
            configured=settings.apple_music_configured,
            last_successful_sync_at=last.get("apple_music"),
            notes=[
                "Album chart positions per storefront "
                f"({', '.join(settings.apple_music_storefront_list)}); a chart position is "
                "a popularity order, not a stream count. Not used in the ranking (PENDING)."
            ],
        ),
        youtube_quota=quota_snapshot(),
        catalog=catalog_coverage(session),
        sync_endpoint_enabled=bool(settings.sync_api_token.get_secret_value()),
        pending=PENDING,
        checked_at=datetime.now(UTC),
    )
