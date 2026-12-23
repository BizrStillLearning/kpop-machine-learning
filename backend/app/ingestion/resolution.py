"""Entity resolution & persistence for the canonical catalog (artists, albums, songs).

Resolution order (external IDs only — names are never used to merge entities, because
homonymous K-pop artists/albums are common):

- Artist: musicbrainz_id -> spotify_artist_id -> create.
- Album:  musicbrainz_release_group_id -> musicbrainz_release_id -> spotify_album_id -> create.
- Song:   (album_id, track_number) — absolute position in the representative release.

Re-running with the same input updates rows in place, so ingestion is idempotent.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import Album, Artist, Song
from app.schemas.external.musicbrainz import MBRelease

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class NormalizedArtist:
    musicbrainz_id: str
    name: str
    artist_type: str | None = None
    spotify_artist_id: str | None = None


@dataclass(frozen=True)
class NormalizedTrack:
    track_number: int
    title: str
    duration_ms: int | None
    musicbrainz_recording_id: str | None


@dataclass(frozen=True)
class NormalizedAlbum:
    musicbrainz_release_group_id: str
    musicbrainz_release_id: str
    title: str
    release_type: str | None
    release_date: date | None
    track_count: int | None
    spotify_album_id: str | None
    # None = the source tracklist is missing or incomplete, so stored songs must not be touched.
    tracks: tuple[NormalizedTrack, ...] | None
    barcode: str | None = None
    title_disambiguation: str | None = None
    tracklist_issue: str | None = None  # why `tracks` is None


def choose_representative_release(
    releases: list[MBRelease], current_release_id: str | None = None
) -> MBRelease | None:
    """Deterministic choice of one release inside a release group.

    Sticky: keeps the currently stored release if it is still part of the group, so re-runs do
    not churn. Otherwise: earliest full date first (undated last), then most tracks, then MBID.
    """
    if not releases:
        return None
    if current_release_id:
        for release in releases:
            if release.id == current_release_id:
                return release

    def key(release: MBRelease) -> tuple[int, str, int, str]:
        has_date = 0 if release.date else 1
        return (has_date, release.date or "", -release.track_count, release.id)

    return sorted(releases, key=key)[0]


def _id_taken(session: Session, column: Any, value: str, own_id: object) -> bool:
    found = session.execute(select(column.class_).where(column == value)).scalar_one_or_none()
    return found is not None and found.id != own_id


def upsert_artist(session: Session, data: NormalizedArtist) -> Artist:
    artist = session.execute(
        select(Artist).where(Artist.musicbrainz_id == data.musicbrainz_id)
    ).scalar_one_or_none()
    if artist is None and data.spotify_artist_id:
        artist = session.execute(
            select(Artist).where(Artist.spotify_artist_id == data.spotify_artist_id)
        ).scalar_one_or_none()
        if artist is not None and artist.musicbrainz_id not in (None, data.musicbrainz_id):
            artist = None  # different MusicBrainz entity: do not merge
    if artist is None:
        artist = Artist(musicbrainz_id=data.musicbrainz_id, name=data.name)
        session.add(artist)
    artist.musicbrainz_id = data.musicbrainz_id
    artist.name = data.name
    if data.artist_type is not None:
        artist.artist_type = data.artist_type
    if data.spotify_artist_id and artist.spotify_artist_id != data.spotify_artist_id:
        if artist.spotify_artist_id is None and not _id_taken(
            session, Artist.spotify_artist_id, data.spotify_artist_id, artist.id
        ):
            artist.spotify_artist_id = data.spotify_artist_id
        else:
            logger.warning(
                "spotify artist id conflict, keeping existing mapping",
                extra={"musicbrainz_id": data.musicbrainz_id, "candidate": data.spotify_artist_id},
            )
    session.flush()
    return artist


def find_album_for_release_group(session: Session, release_group_id: str) -> Album | None:
    return session.execute(
        select(Album).where(Album.musicbrainz_release_group_id == release_group_id)
    ).scalar_one_or_none()


def upsert_album(session: Session, artist: Artist, data: NormalizedAlbum) -> Album:
    album = find_album_for_release_group(session, data.musicbrainz_release_group_id)
    if album is None:
        album = session.execute(
            select(Album).where(Album.musicbrainz_release_id == data.musicbrainz_release_id)
        ).scalar_one_or_none()
    if album is None and data.spotify_album_id:
        album = session.execute(
            select(Album).where(Album.spotify_album_id == data.spotify_album_id)
        ).scalar_one_or_none()
        if album is not None and album.musicbrainz_release_group_id not in (
            None,
            data.musicbrainz_release_group_id,
        ):
            album = None
    if album is None:
        album = Album(artist_id=artist.id, title=data.title)
        session.add(album)

    album.artist_id = artist.id
    album.title = data.title
    album.title_disambiguation = data.title_disambiguation
    album.musicbrainz_release_group_id = data.musicbrainz_release_group_id
    if album.musicbrainz_release_id != data.musicbrainz_release_id and _id_taken(
        session, Album.musicbrainz_release_id, data.musicbrainz_release_id, album.id
    ):
        raise ValueError(f"release {data.musicbrainz_release_id} already belongs to another album")
    album.musicbrainz_release_id = data.musicbrainz_release_id
    album.release_type = data.release_type
    album.release_date = data.release_date
    if data.barcode is not None:
        album.barcode = data.barcode
    if data.spotify_album_id and album.spotify_album_id != data.spotify_album_id:
        if album.spotify_album_id is None and not _id_taken(
            session, Album.spotify_album_id, data.spotify_album_id, album.id
        ):
            album.spotify_album_id = data.spotify_album_id
        else:
            logger.warning(
                "spotify album id conflict, keeping existing mapping",
                extra={"release_group": data.musicbrainz_release_group_id},
            )
    session.flush()
    if _sync_songs(session, album, data):
        album.track_count = data.track_count  # kept with the songs it describes
        session.flush()
    return album


def _sync_songs(session: Session, album: Album, data: NormalizedAlbum) -> bool:
    """Mirror the source tracklist onto the album's songs; False = stored songs left untouched.

    Songs are only rewritten or deleted from a complete tracklist. A missing or incomplete one,
    or an empty one while songs are stored, is never read as "the album has no tracks".
    """
    existing = {
        song.track_number: song
        for song in session.execute(select(Song).where(Song.album_id == album.id)).scalars()
    }
    reason = data.tracklist_issue
    if reason is None and not data.tracks and existing:
        reason = "source tracklist is empty"
    if reason is not None or data.tracks is None:
        logger.warning(
            "tracklist not applied, stored songs kept: %s",
            reason,
            extra={
                "album_id": str(album.id),
                "release": data.musicbrainz_release_id,
                "release_group": data.musicbrainz_release_group_id,
                "songs_kept": len(existing),
            },
        )
        return False
    tracks = data.tracks
    for track in tracks:
        song = existing.get(track.track_number)
        if song is None:
            song = Song(album_id=album.id, track_number=track.track_number, title=track.title)
            session.add(song)
        song.title = track.title
        song.duration_ms = track.duration_ms
        if song.musicbrainz_recording_id != track.musicbrainz_recording_id:
            song.musicbrainz_recording_id = track.musicbrainz_recording_id
            song.is_title_track = None  # unknown for a different recording
    positions = {t.track_number for t in tracks}
    stale = [n for n in existing if n not in positions]
    if stale:
        logger.info(
            "songs removed: track positions no longer on the source release",
            extra={
                "album_id": str(album.id),
                "release": data.musicbrainz_release_id,
                "removed_positions": sorted(stale),
            },
        )
        session.execute(delete(Song).where(Song.album_id == album.id, Song.track_number.in_(stale)))
    session.flush()
    return True
