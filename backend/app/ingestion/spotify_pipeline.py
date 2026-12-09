"""Spotify daily snapshot: Extract -> Validate -> Normalize -> Persist (external_platform_metrics).

- One row per (album, UTC snapshot_date); re-running the same day updates it (idempotent upsert).
- `popularity`/`followers` may be absent (removed from Web API responses in Feb 2026): they are
  stored as NULL and the row is `UNAVAILABLE` when popularity is missing — never 0.
- Popularity is an algorithmic 0–100 indicator, not a stream count; changes in it are not stream
  growth.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError, ExternalNotFoundError, NotFoundError
from app.db.enums import DataStatus, IngestionSource, Platform
from app.db.models import Album, Artist, ExternalPlatformMetric
from app.ingestion.musicbrainz_pipeline import IngestionResult
from app.ingestion.normalize import is_valid_spotify_id
from app.ingestion.runs import IngestionRunTracker
from app.integrations.spotify import SpotifyClient
from app.schemas.external.spotify import SpotifyAlbum, SpotifyArtist

logger = logging.getLogger(__name__)

_MISSING = object()


class SpotifySnapshotIngestion:
    def __init__(
        self,
        client: SpotifyClient,
        factory: sessionmaker[Session],
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.client = client
        self.factory = factory
        self.now = now

    def run(self, album_ids: list[uuid.UUID] | None = None) -> IngestionResult:
        tracker = IngestionRunTracker(self.factory, IngestionSource.SPOTIFY)
        run_id = tracker.start()
        artist_cache: dict[str, SpotifyArtist | None] = {}
        try:
            for album_id, spotify_album_id, spotify_artist_id in self._targets(album_ids):
                try:
                    self._snapshot_album(
                        run_id, album_id, spotify_album_id, spotify_artist_id, artist_cache
                    )
                    tracker.stats.processed += 1
                except (AppError, ValueError, SQLAlchemyError) as exc:
                    tracker.stats.record_error(f"album {album_id}: {exc}")
        except Exception as exc:
            tracker.finish(fatal_error=f"{type(exc).__name__}: {exc}")
            raise
        status = tracker.finish()
        return IngestionResult(str(run_id), status, tracker.stats.processed, tracker.stats.failed)

    def _targets(
        self, album_ids: list[uuid.UUID] | None
    ) -> list[tuple[uuid.UUID, str, str | None]]:
        with self.factory() as session:
            stmt = (
                select(Album.id, Album.spotify_album_id, Artist.spotify_artist_id)
                .join(Artist, Artist.id == Album.artist_id)
                .where(Album.spotify_album_id.is_not(None))
                .order_by(Album.id)
            )
            if album_ids:
                stmt = stmt.where(Album.id.in_(album_ids))
            return [(a, s, art) for a, s, art in session.execute(stmt).all() if s]

    def _fetch_artist(
        self, spotify_artist_id: str | None, cache: dict[str, SpotifyArtist | None]
    ) -> SpotifyArtist | None:
        if not spotify_artist_id:
            return None
        if spotify_artist_id not in cache:
            try:
                cache[spotify_artist_id] = self.client.get_artist(spotify_artist_id)
            except ExternalNotFoundError:
                cache[spotify_artist_id] = None
        return cache[spotify_artist_id]

    def _snapshot_album(
        self,
        run_id: uuid.UUID,
        album_id: uuid.UUID,
        spotify_album_id: str,
        spotify_artist_id: str | None,
        artist_cache: dict[str, SpotifyArtist | None],
    ) -> None:
        sp_album: SpotifyAlbum | None
        try:
            sp_album = self.client.get_album(spotify_album_id)
        except ExternalNotFoundError:
            sp_album = None
        artist = self._fetch_artist(spotify_artist_id, artist_cache)

        fetched_at = self.now()
        popularity = sp_album.popularity if sp_album else None
        followers = artist.followers_total if artist else None
        values = {
            "album_id": album_id,
            "album_video_id": None,
            "ingestion_run_id": run_id,
            "platform": Platform.SPOTIFY.value,
            "snapshot_date": fetched_at.astimezone(UTC).date(),
            "data_status": (
                DataStatus.VALID.value if popularity is not None else DataStatus.UNAVAILABLE.value
            ),
            "spotify_popularity": popularity,
            "spotify_artist_followers": followers,
            "fetched_at": fetched_at,
            "expires_at": None,
        }
        with self.factory() as session, session.begin():
            upsert_spotify_metric(session, values)
            if sp_album is not None:
                album = session.get(Album, album_id)
                if album is not None:
                    if album.cover_image_url is None and sp_album.largest_image_url:
                        album.cover_image_url = sp_album.largest_image_url
                    if album.track_count is None and sp_album.total_tracks is not None:
                        album.track_count = sp_album.total_tracks


def upsert_spotify_metric(session: Session, values: Mapping[str, object]) -> None:
    stmt = insert(ExternalPlatformMetric).values(**values)
    update_cols = {
        c: stmt.excluded[c]
        for c in (
            "ingestion_run_id",
            "data_status",
            "spotify_popularity",
            "spotify_artist_followers",
            "fetched_at",
        )
    }
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=["album_id", "snapshot_date"],
            index_where=text("platform = 'spotify'"),
            set_=update_cols,
        )
    )


def link_spotify_album(session: Session, album_id: uuid.UUID, spotify_album_id: str) -> Album:
    """Manual, operator-verified mapping of an album to its Spotify album ID."""
    if not is_valid_spotify_id(spotify_album_id):
        raise ValueError("spotify album id must be a 22-character base62 ID")
    album = session.get(Album, album_id)
    if album is None:
        raise NotFoundError(f"album {album_id} not found")
    owner = session.execute(
        select(Album).where(Album.spotify_album_id == spotify_album_id)
    ).scalar_one_or_none()
    if owner is not None and owner.id != album.id:
        raise ValueError(f"spotify album id already linked to album {owner.id}")
    album.spotify_album_id = spotify_album_id
    session.flush()
    return album


def link_spotify_artist(session: Session, artist_id: uuid.UUID, spotify_artist_id: str) -> Artist:
    if not is_valid_spotify_id(spotify_artist_id):
        raise ValueError("spotify artist id must be a 22-character base62 ID")
    artist = session.get(Artist, artist_id)
    if artist is None:
        raise NotFoundError(f"artist {artist_id} not found")
    owner = session.execute(
        select(Artist).where(Artist.spotify_artist_id == spotify_artist_id)
    ).scalar_one_or_none()
    if owner is not None and owner.id != artist.id:
        raise ValueError(f"spotify artist id already linked to artist {owner.id}")
    artist.spotify_artist_id = spotify_artist_id
    session.flush()
    return artist


def today_utc() -> date:
    return datetime.now(UTC).date()
