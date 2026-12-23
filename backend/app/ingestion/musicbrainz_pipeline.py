"""MusicBrainz ingestion: Extract -> Validate -> Normalize -> Resolve Entities -> Persist.

Each release group is persisted in its own transaction, so one failure never discards the
rest of the run (partial failure => run status `partial`).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError, ExternalAPIError
from app.db.enums import IngestionSource, IngestionStatus
from app.db.models import Artist
from app.ingestion import normalize as nz
from app.ingestion.resolution import (
    NormalizedAlbum,
    NormalizedArtist,
    NormalizedTrack,
    choose_representative_release,
    find_album_for_release_group,
    upsert_album,
    upsert_artist,
)
from app.ingestion.runs import IngestionRunTracker
from app.integrations.musicbrainz import MusicBrainzClient
from app.schemas.external.musicbrainz import MBArtist, MBRelation, MBRelease, MBReleaseGroup

logger = logging.getLogger(__name__)


@dataclass
class IngestionResult:
    run_id: str
    status: IngestionStatus
    processed: int
    failed: int
    skipped: int = 0


def _spotify_from_relations(relations: list[MBRelation], kind: str) -> str | None:
    for rel in relations:
        if rel.url is not None:
            found = nz.spotify_id_from_url(rel.url.resource, kind)
            if found:
                return found
    return None


def normalize_artist(payload: MBArtist) -> NormalizedArtist:
    mbid = nz.normalize_mbid(payload.id)
    name = nz.normalize_text(payload.name)
    if not mbid or not name:
        raise ValueError(f"artist payload missing valid id/name: {payload.id!r}")
    return NormalizedArtist(
        musicbrainz_id=mbid,
        name=name,
        artist_type=nz.normalize_artist_type(payload.type),
        spotify_artist_id=_spotify_from_relations(payload.relations, "artist"),
    )


def normalize_album(group: MBReleaseGroup, release: MBRelease) -> NormalizedAlbum:
    rg_id = nz.normalize_mbid(group.id)
    rel_id = nz.normalize_mbid(release.id)
    title = nz.normalize_text(group.title)
    if not rg_id or not rel_id or not title:
        raise ValueError(f"release group payload missing id/title: {group.id!r}")
    tracks: list[NormalizedTrack] = []
    position = 0
    for medium in sorted(release.media, key=lambda m: m.position or 0):
        for track in sorted(medium.tracks, key=lambda t: t.position or 0):
            position += 1
            track_title = nz.normalize_text(track.title)
            if not track_title:
                raise ValueError(f"release {rel_id}: track {position} has no title")
            length = (
                track.length
                if track.length is not None
                else (track.recording.length if track.recording else None)
            )
            tracks.append(
                NormalizedTrack(
                    track_number=position,
                    title=track_title,
                    duration_ms=length if length and length > 0 else None,
                    musicbrainz_recording_id=nz.normalize_mbid(
                        track.recording.id if track.recording else None
                    ),
                )
            )
    track_count = release.track_count if release.media else None
    issue = _tracklist_issue(release)
    return NormalizedAlbum(
        musicbrainz_release_group_id=rg_id,
        musicbrainz_release_id=rel_id,
        title_disambiguation=nz.normalize_text(group.disambiguation),
        title=title,
        release_type=nz.normalize_release_type(group.primary_type),
        release_date=nz.parse_full_date(group.first_release_date),
        track_count=track_count,
        spotify_album_id=_spotify_from_relations(release.relations, "album"),
        tracks=None if issue else tuple(tracks),
        barcode=nz.normalize_barcode(release.barcode),
        tracklist_issue=issue,
    )


def _tracklist_issue(release: MBRelease) -> str | None:
    """Why the release's tracklist cannot be trusted as complete, or None when it can.

    Complete = media are present and every medium lists as many tracks as its `track-count`.
    A release whose media all declare 0 tracks is a complete, empty tracklist.
    """
    if not release.media:
        return "release has no media (tracklist not returned)"
    for medium in release.media:
        if len(medium.tracks) != medium.track_count:
            return (
                f"medium {medium.position} lists {len(medium.tracks)} of "
                f"{medium.track_count} tracks (tracklist incomplete)"
            )
    return None


class MusicBrainzIngestion:
    def __init__(
        self,
        client: MusicBrainzClient,
        factory: sessionmaker[Session],
        release_types: list[str],
    ) -> None:
        self.client = client
        self.factory = factory
        self.release_types = release_types

    def run(self, artist_mbids: Iterable[str]) -> IngestionResult:
        tracker = IngestionRunTracker(self.factory, IngestionSource.MUSICBRAINZ)
        run_id = tracker.start()
        skipped = 0
        try:
            for raw in dict.fromkeys(artist_mbids):
                mbid = nz.normalize_mbid(raw)
                if mbid is None:
                    tracker.stats.record_error(f"invalid artist MBID: {raw!r}")
                    continue
                skipped += self._ingest_artist(mbid, tracker)
        except Exception as exc:  # unexpected: record and re-raise after finalizing the run
            tracker.finish(fatal_error=f"{type(exc).__name__}: {exc}")
            logger.exception("musicbrainz ingestion aborted", extra={"run_id": str(run_id)})
            raise
        status = tracker.finish()
        return IngestionResult(
            str(run_id), status, tracker.stats.processed, tracker.stats.failed, skipped
        )

    def _ingest_artist(self, mbid: str, tracker: IngestionRunTracker) -> int:
        try:
            artist_data = normalize_artist(self.client.get_artist(mbid))
            with self.factory() as session, session.begin():
                upsert_artist(session, artist_data)
            tracker.stats.processed += 1
        except (AppError, ValueError, SQLAlchemyError) as exc:
            tracker.stats.record_error(f"artist {mbid}: {exc}")
            return 0

        skipped = 0
        try:
            groups = list(self.client.iter_release_groups(mbid, self.release_types))
        except ExternalAPIError as exc:
            tracker.stats.record_error(f"artist {mbid} release groups: {exc}")
            return 0
        for group in groups:
            if group.secondary_types:  # compilations, live, remix, soundtrack, ...
                skipped += 1
                continue
            try:
                if self._ingest_release_group(group, mbid):
                    tracker.stats.processed += 1
                else:
                    skipped += 1
            except (AppError, ValueError, SQLAlchemyError) as exc:
                tracker.stats.record_error(f"release group {group.id}: {exc}")
        return skipped

    def _ingest_release_group(self, group: MBReleaseGroup, synced_artist_mbid: str) -> bool:
        releases = self.client.list_official_releases(group.id)
        with self.factory() as session:
            existing = find_album_for_release_group(session, group.id)
            current_release = existing.musicbrainz_release_id if existing else None
        chosen = choose_representative_release(releases, current_release)
        if chosen is None:
            return False  # no official release: nothing verifiable to store
        release = self.client.get_release(chosen.id)
        album_data = normalize_album(group, release)

        credit = group.artist_credit[0].artist if group.artist_credit else None
        with self.factory() as session, session.begin():
            artist = self._resolve_album_artist(session, credit, synced_artist_mbid)
            upsert_album(session, artist, album_data)
        return True

    @staticmethod
    def _resolve_album_artist(session: Session, credit: object, fallback_mbid: str) -> Artist:
        credit_mbid = nz.normalize_mbid(getattr(credit, "id", None))
        credit_name = nz.normalize_text(getattr(credit, "name", None))
        if credit_mbid and credit_mbid != fallback_mbid and credit_name:
            return upsert_artist(
                session, NormalizedArtist(musicbrainz_id=credit_mbid, name=credit_name)
            )
        artist = session.execute(
            select(Artist).where(Artist.musicbrainz_id == fallback_mbid)
        ).scalar_one()
        return artist
