"""Album catalog for catalog groups: Fetch (MusicBrainz release browse) -> Validate -> Normalize ->
Store, plus front-cover URLs from the Cover Art Archive (CAA).

- One paged browse per group returns every official album/EP release with its release group,
  tracks, URL relations and CAA flags (far fewer requests than one lookup per release).
- Only release groups whose PRIMARY credited artist is the group itself are stored. Releases on
  which the group is a secondary credit (collaborations, member solo work "feat." the group)
  are skipped, so solo/other-artist albums are never mixed into the group's catalog.
- Compilations, live, remix, soundtrack, ... (secondary types) are skipped as before.
- Artwork: the CAA front image of the representative release; otherwise the release-group front
  (a cover of another edition of the same album). Only set when CAA reports a front image, never
  guessed, and never replaces a cover that came from another source.
- Idempotent: albums are keyed by MusicBrainz release group (same resolver as the MB pipeline).
"""

from __future__ import annotations

import logging
import uuid
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError
from app.db.enums import IngestionSource
from app.db.models import Artist
from app.ingestion import normalize as nz
from app.ingestion.musicbrainz_pipeline import IngestionResult, normalize_album
from app.ingestion.resolution import (
    choose_representative_release,
    find_album_for_release_group,
    upsert_album,
)
from app.ingestion.runs import IngestionRunTracker
from app.integrations.musicbrainz import MusicBrainzClient
from app.schemas.external.musicbrainz import MBRelease

logger = logging.getLogger(__name__)

CAA_BASE = "https://coverartarchive.org"
CAA_SIZE = 500


def cover_url(representative: MBRelease, group_releases: list[MBRelease]) -> str | None:
    caa = representative.cover_art_archive
    if caa is not None and caa.front:
        return f"{CAA_BASE}/release/{representative.id}/front-{CAA_SIZE}"
    rg = representative.release_group
    if rg is not None and any(
        r.cover_art_archive and r.cover_art_archive.front for r in group_releases
    ):
        return f"{CAA_BASE}/release-group/{rg.id}/front-{CAA_SIZE}"
    return None


def is_caa_url(url: str | None) -> bool:
    return bool(url and url.startswith(f"{CAA_BASE}/"))


@dataclass
class AlbumCatalogResult(IngestionResult):
    groups: int = 0
    albums: int = 0
    albums_with_cover: int = 0
    skipped_other_primary_artist: int = 0
    skipped_secondary_types: int = 0
    groups_without_albums: int = 0


class AlbumCatalogIngestion:
    def __init__(
        self,
        client: MusicBrainzClient,
        factory: sessionmaker[Session],
        release_types: list[str],
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.client = client
        self.factory = factory
        self.release_types = release_types
        self.now = now

    def _targets(
        self, artist_ids: list[uuid.UUID] | None, limit: int | None
    ) -> list[tuple[uuid.UUID, str]]:
        with self.factory() as session:
            stmt = select(Artist.id, Artist.musicbrainz_id).where(
                Artist.musicbrainz_id.is_not(None)
            )
            if artist_ids:
                stmt = stmt.where(Artist.id.in_(artist_ids))
            else:
                stmt = stmt.where(
                    Artist.catalog_synced_at.is_not(None), Artist.artist_type == "group"
                )
            stmt = stmt.order_by(Artist.name, Artist.id)
            if limit:
                stmt = stmt.limit(limit)
            return [(a, m) for a, m in session.execute(stmt).all() if m]

    def run(
        self, artist_ids: list[uuid.UUID] | None = None, *, limit: int | None = None
    ) -> AlbumCatalogResult:
        tracker = IngestionRunTracker(self.factory, IngestionSource.MUSICBRAINZ)
        run_id = tracker.start()
        result = AlbumCatalogResult(str(run_id), tracker.stats.final_status(), 0, 0)
        try:
            for artist_id, mbid in self._targets(artist_ids, limit):
                result.groups += 1
                try:
                    stored = self._sync_group(artist_id, mbid, tracker, result)
                except (AppError, ValueError) as exc:
                    tracker.stats.record_error(f"artist {mbid} releases: {exc}")
                    continue
                if stored == 0:
                    result.groups_without_albums += 1
        except Exception as exc:
            tracker.finish(fatal_error=f"{type(exc).__name__}: {exc}")
            logger.exception("album catalog aborted", extra={"run_id": str(run_id)})
            raise
        result.status = tracker.finish()
        result.processed, result.failed = tracker.stats.processed, tracker.stats.failed
        return result

    def _sync_group(
        self,
        artist_id: uuid.UUID,
        mbid: str,
        tracker: IngestionRunTracker,
        result: AlbumCatalogResult,
    ) -> int:
        by_group: dict[str, list[MBRelease]] = defaultdict(list)
        for release in self.client.iter_artist_releases(mbid, self.release_types):
            rg = release.release_group
            if rg is None:
                continue
            by_group[rg.id].append(release)

        stored = 0
        for rg_id, releases in by_group.items():
            rg = releases[0].release_group
            assert rg is not None
            if rg.secondary_types:
                result.skipped_secondary_types += 1
                continue
            credits = rg.artist_credit or releases[0].artist_credit
            primary = nz.normalize_mbid(credits[0].artist.id) if credits else None
            if primary != mbid:
                result.skipped_other_primary_artist += 1
                continue
            try:
                if self._store(artist_id, rg_id, releases, result):
                    stored += 1
                    tracker.stats.processed += 1
            except (AppError, ValueError, SQLAlchemyError) as exc:
                tracker.stats.record_error(f"release group {rg_id}: {exc}")
        return stored

    def _store(
        self,
        artist_id: uuid.UUID,
        rg_id: str,
        releases: list[MBRelease],
        result: AlbumCatalogResult,
    ) -> bool:
        with self.factory() as session, session.begin():
            existing = find_album_for_release_group(session, rg_id)
            chosen = choose_representative_release(
                releases, existing.musicbrainz_release_id if existing else None
            )
            if chosen is None or chosen.release_group is None:
                return False
            artist = session.get(Artist, artist_id)
            if artist is None:
                return False
            album = upsert_album(session, artist, normalize_album(chosen.release_group, chosen))
            cover = cover_url(chosen, releases)
            if album.cover_image_url is None or is_caa_url(album.cover_image_url):
                album.cover_image_url = cover  # refresh our own CAA link; keep other sources
            album.catalog_synced_at = self.now()
            result.albums += 1
            if album.cover_image_url:
                result.albums_with_cover += 1
        return True
