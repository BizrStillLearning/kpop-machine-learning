"""Spotify catalog sync: Fetch -> Validate -> Match -> Store, for artists that have a Spotify ID.

Matching is by identifiers only (never by title, because K-pop titles collide often):
- artist: the Spotify artist ID comes from MusicBrainz URL relations or `kpop link-spotify`;
- album: an existing `albums.spotify_album_id`, otherwise an exact UPC/EAN match between Spotify
  `external_ids.upc` and the MusicBrainz release barcode of an album of the same artist;
- track: Spotify track IDs are attached by absolute position only when the Spotify album and the
  stored release have the same number of tracks.
Spotify albums that match nothing are counted as `unmatched` and NOT stored (no invented albums).
Spotify popularity/followers are not read here (removed from the Web API in Feb 2026).
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError, ExternalNotFoundError
from app.db.enums import IngestionSource
from app.db.models import Album, Artist, Song
from app.ingestion.musicbrainz_pipeline import IngestionResult
from app.ingestion.normalize import normalize_barcode, normalize_text, same_barcode
from app.ingestion.resolution import _id_taken
from app.ingestion.runs import IngestionRunTracker
from app.integrations.spotify import SpotifyClient
from app.schemas.external.spotify import SpotifyAlbum

logger = logging.getLogger(__name__)


@dataclass
class SpotifyCatalogResult(IngestionResult):
    albums_linked: int = 0
    tracks_linked: int = 0
    unmatched_spotify_albums: int = 0


@dataclass
class _AlbumRow:
    id: uuid.UUID
    spotify_album_id: str | None
    barcode: str | None


class SpotifyCatalogSync:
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
        self.albums_linked = self.tracks_linked = self.unmatched = 0

    def _targets(self, artist_ids: list[uuid.UUID] | None) -> list[tuple[uuid.UUID, str]]:
        with self.factory() as session:
            stmt = select(Artist.id, Artist.spotify_artist_id).where(
                Artist.spotify_artist_id.is_not(None)
            )
            if artist_ids:
                stmt = stmt.where(Artist.id.in_(artist_ids))
            else:
                stmt = stmt.where(Artist.catalog_synced_at.is_not(None))
            return [(a, s) for a, s in session.execute(stmt.order_by(Artist.name)).all() if s]

    def run(self, artist_ids: list[uuid.UUID] | None = None) -> SpotifyCatalogResult:
        tracker = IngestionRunTracker(self.factory, IngestionSource.SPOTIFY)
        run_id = tracker.start()
        try:
            for artist_id, spotify_artist_id in self._targets(artist_ids):
                try:
                    self._sync_artist(artist_id, spotify_artist_id)
                    tracker.stats.processed += 1
                except (AppError, ValueError, SQLAlchemyError) as exc:
                    tracker.stats.record_error(f"artist {artist_id}: {exc}")
        except Exception as exc:
            tracker.finish(fatal_error=f"{type(exc).__name__}: {exc}")
            raise
        status = tracker.finish()
        return SpotifyCatalogResult(
            str(run_id),
            status,
            tracker.stats.processed,
            tracker.stats.failed,
            albums_linked=self.albums_linked,
            tracks_linked=self.tracks_linked,
            unmatched_spotify_albums=self.unmatched,
        )

    def _sync_artist(self, artist_id: uuid.UUID, spotify_artist_id: str) -> None:
        sp_artist = self.client.get_artist(spotify_artist_id)
        with self.factory() as session, session.begin():
            artist = session.get(Artist, artist_id)
            if artist is None:
                return
            if normalize_text(sp_artist.name) != normalize_text(artist.name):
                logger.info(  # names may differ by script/casing; the ID link stays authoritative
                    "spotify artist name differs from catalog name",
                    extra={"artist_id": str(artist_id)},
                )
            artist.image_url = sp_artist.largest_image_url or artist.image_url
            artist.spotify_synced_at = self.now()
            rows = [
                _AlbumRow(a.id, a.spotify_album_id, a.barcode)
                for a in session.execute(select(Album).where(Album.artist_id == artist_id))
                .scalars()
                .all()
            ]
        linked = {r.spotify_album_id: r for r in rows if r.spotify_album_id}
        candidates = [r for r in rows if not r.spotify_album_id and r.barcode]

        for simple in self.client.iter_artist_albums(spotify_artist_id):
            target = linked.get(simple.id)
            if target is None and not candidates:
                self.unmatched += 1
                continue
            try:
                sp_album = self.client.get_album(simple.id)
            except ExternalNotFoundError:
                continue
            if target is None:
                upc = normalize_barcode(
                    sp_album.external_ids.upc if sp_album.external_ids else None
                )
                target = next((r for r in candidates if same_barcode(r.barcode, upc)), None)
                if target is None:
                    self.unmatched += 1
                    continue
                candidates.remove(target)
            self._store_album(target.id, sp_album)

    def _store_album(self, album_id: uuid.UUID, sp_album: SpotifyAlbum) -> None:
        track_ids = self.client.album_track_ids(sp_album)
        with self.factory() as session, session.begin():
            album = session.get(Album, album_id)
            if album is None:
                return
            if album.spotify_album_id is None:
                if _id_taken(session, Album.spotify_album_id, sp_album.id, album.id):
                    logger.warning(
                        "spotify album already linked elsewhere", extra={"id": sp_album.id}
                    )
                    return
                album.spotify_album_id = sp_album.id
                self.albums_linked += 1
            if album.cover_image_url is None and sp_album.largest_image_url:
                album.cover_image_url = sp_album.largest_image_url
            if album.track_count is None and sp_album.total_tracks is not None:
                album.track_count = sp_album.total_tracks
            songs = (
                session.execute(
                    select(Song).where(Song.album_id == album.id).order_by(Song.track_number)
                )
                .scalars()
                .all()
            )
            if songs and len(songs) == len(track_ids):
                for song, (_, _, track_id) in zip(songs, track_ids, strict=True):
                    if song.spotify_track_id is None and not _id_taken(
                        session, Song.spotify_track_id, track_id, song.id
                    ):
                        song.spotify_track_id = track_id
                        self.tracks_linked += 1
