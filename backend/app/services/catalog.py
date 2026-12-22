"""Read services for albums (list, detail, compare). All lookups are batched — no N+1 queries."""

from __future__ import annotations

import math
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from sqlalchemy import Select, and_, extract, func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.db.enums import DataStatus, Platform
from app.db.models import Album, AlbumVideo, Artist, Song
from app.db.models import ExternalPlatformMetric as M
from app.schemas.api import (
    YOUTUBE_DISABLED_NOTE,
    AlbumComparisonItem,
    AlbumDetail,
    AlbumSummary,
    AlbumVideoOut,
    ArtistRef,
    PaginatedAlbums,
    SongOut,
    SourceIds,
    SpotifyMetrics,
    YouTubeMetrics,
)

#: A Spotify snapshot older than this is reported as STALE at read time.
SPOTIFY_FRESHNESS = timedelta(days=7)


@dataclass(frozen=True)
class AlbumListParams:
    search: str | None = None
    artist_id: uuid.UUID | None = None
    release_year: int | None = None
    release_month: str | None = None  # YYYY-MM
    release_type: str | None = None
    artist: str | None = None  # substring of the artist/group name
    sort_by: Literal["release_date", "spotify_popularity"] = "release_date"
    order: Literal["asc", "desc"] = "desc"
    page: int = 1
    limit: int = 20


def _latest_spotify_subquery() -> Select:
    return (
        select(
            M.album_id.label("album_id"),
            M.spotify_popularity.label("popularity"),
        )
        .where(M.platform == Platform.SPOTIFY.value)
        .ext(distinct_on(M.album_id))
        .order_by(M.album_id, M.snapshot_date.desc())
    )


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_albums(session: Session, params: AlbumListParams) -> PaginatedAlbums:
    latest = _latest_spotify_subquery().subquery("latest_spotify")
    filters = []
    if params.search:
        pattern = f"%{_escape_like(params.search.strip())}%"
        filters.append(
            or_(Album.title.ilike(pattern, escape="\\"), Artist.name.ilike(pattern, escape="\\"))
        )
    if params.artist_id:
        filters.append(Album.artist_id == params.artist_id)
    if params.artist:
        filters.append(Artist.name.ilike(f"%{_escape_like(params.artist.strip())}%", escape="\\"))
    if params.release_type:
        filters.append(Album.release_type == params.release_type)
    if params.release_year:
        filters.append(extract("year", Album.release_date) == params.release_year)
    if params.release_month:
        year, month = (int(p) for p in params.release_month.split("-"))
        filters.append(
            and_(
                extract("year", Album.release_date) == year,
                extract("month", Album.release_date) == month,
            )
        )

    base = (
        select(Album, Artist, latest.c.popularity)
        .join(Artist, Artist.id == Album.artist_id)
        .outerjoin(latest, latest.c.album_id == Album.id)
        .where(*filters)
    )
    total = session.execute(
        select(func.count()).select_from(base.with_only_columns(Album.id).subquery())
    ).scalar_one()

    sort_col = Album.release_date if params.sort_by == "release_date" else latest.c.popularity
    primary = sort_col.asc().nulls_last() if params.order == "asc" else sort_col.desc().nulls_last()
    rows = session.execute(
        base.order_by(primary, Album.title.asc(), Album.id.asc())
        .offset((params.page - 1) * params.limit)
        .limit(params.limit)
    ).all()
    items = [_summary(album, artist, popularity) for album, artist, popularity in rows]
    return PaginatedAlbums(
        page=params.page,
        limit=params.limit,
        total_items=total,
        total_pages=math.ceil(total / params.limit) if total else 0,
        items=items,
    )


def cover_source(url: str | None) -> Literal["cover_art_archive", "spotify", "other"] | None:
    if not url:
        return None
    if url.startswith("https://coverartarchive.org/"):
        return "cover_art_archive"
    if ".scdn.co/" in url:
        return "spotify"
    return "other"


def _summary(album: Album, artist: Artist, popularity: int | None) -> AlbumSummary:
    return AlbumSummary(
        id=album.id,
        title=album.title,
        title_disambiguation=album.title_disambiguation,
        artist=ArtistRef(id=artist.id, name=artist.name, artist_type=artist.artist_type),
        release_type=album.release_type,
        release_date=album.release_date,
        track_count=album.track_count,
        cover_image_url=album.cover_image_url,
        cover_image_source=cover_source(album.cover_image_url),
        spotify_url=(
            f"https://open.spotify.com/album/{album.spotify_album_id}"
            if album.spotify_album_id
            else None
        ),
        musicbrainz_url=(
            f"https://musicbrainz.org/release-group/{album.musicbrainz_release_group_id}"
            if album.musicbrainz_release_group_id
            else None
        ),
        catalog_synced_at=album.catalog_synced_at,
        spotify_popularity=popularity,
    )


def summaries_by_id(
    session: Session, album_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, AlbumSummary]:
    if not album_ids:
        return {}
    latest = _latest_spotify_subquery().where(M.album_id.in_(album_ids)).subquery("latest_spotify")
    rows = session.execute(
        select(Album, Artist, latest.c.popularity)
        .join(Artist, Artist.id == Album.artist_id)
        .outerjoin(latest, latest.c.album_id == Album.id)
        .where(Album.id.in_(album_ids))
    ).all()
    return {album.id: _summary(album, artist, pop) for album, artist, pop in rows}


# -- detail / compare --------------------------------------------------------------------------
def _spotify_block(row: M | None, now: datetime) -> SpotifyMetrics:
    if row is None:
        return SpotifyMetrics(
            popularity=None,
            artist_followers=None,
            data_status="UNAVAILABLE",
            snapshot_date=None,
            last_updated_at=None,
        )
    status = row.data_status
    if status == DataStatus.VALID.value and now - row.fetched_at > SPOTIFY_FRESHNESS:
        status = DataStatus.STALE.value
    return SpotifyMetrics(
        popularity=row.spotify_popularity,
        artist_followers=row.spotify_artist_followers,
        data_status=status,
        snapshot_date=row.snapshot_date,
        last_updated_at=row.fetched_at,
    )


def _youtube_block(
    enabled: bool, video: AlbumVideo | None, row: M | None, now: datetime
) -> YouTubeMetrics:
    if not enabled:
        return YouTubeMetrics(
            integration_status="DISABLED_PENDING_COMPLIANCE",
            youtube_video_id=None,
            view_count=None,
            like_count=None,
            comment_count=None,
            data_status="UNAVAILABLE",
            last_updated_at=None,
            note=YOUTUBE_DISABLED_NOTE,
        )
    usable = (
        row is not None
        and row.expires_at is not None
        and row.expires_at > now
        and row.data_status in (DataStatus.VALID.value, DataStatus.STALE.value)
    )
    return YouTubeMetrics(
        integration_status="ENABLED",
        youtube_video_id=video.youtube_video_id if video else None,
        view_count=row.youtube_view_count if usable and row else None,
        like_count=row.youtube_like_count if usable and row else None,
        comment_count=row.youtube_comment_count if usable and row else None,
        data_status=(row.data_status if usable and row else "UNAVAILABLE"),
        last_updated_at=row.fetched_at if usable and row else None,
    )


def album_details(
    session: Session,
    settings: Settings,
    album_ids: Sequence[uuid.UUID],
    *,
    include_children: bool,
    now: datetime | None = None,
) -> list[AlbumComparisonItem]:
    """Return albums in the requested order. Raises NotFoundError listing every missing ID."""
    now = now or datetime.now(UTC)
    ids = list(album_ids)
    rows = session.execute(
        select(Album, Artist).join(Artist, Artist.id == Album.artist_id).where(Album.id.in_(ids))
    ).all()
    by_id = {album.id: (album, artist) for album, artist in rows}
    missing = [str(i) for i in ids if i not in by_id]
    if missing:
        raise NotFoundError(
            "One or more albums were not found", details={"missing_album_ids": missing}
        )

    spotify_rows = {
        r.album_id: r
        for r in session.execute(
            select(M)
            .where(M.platform == Platform.SPOTIFY.value, M.album_id.in_(ids))
            .ext(distinct_on(M.album_id))
            .order_by(M.album_id, M.snapshot_date.desc())
        ).scalars()
    }
    videos = (
        session.execute(
            select(AlbumVideo)
            .where(AlbumVideo.album_id.in_(ids))
            .order_by(AlbumVideo.album_id, AlbumVideo.is_primary.desc(), AlbumVideo.created_at)
        )
        .scalars()
        .all()
    )
    primary_video = {v.album_id: v for v in videos if v.is_primary}

    yt_enabled = settings.youtube_compliance_approved
    youtube_rows: dict[uuid.UUID, M] = {}
    if yt_enabled and primary_video:
        youtube_rows = {
            r.album_id: r
            for r in session.execute(
                select(M)
                .where(
                    M.platform == Platform.YOUTUBE.value,
                    M.album_video_id.in_([v.id for v in primary_video.values()]),
                )
                .ext(distinct_on(M.album_id))
                .order_by(M.album_id, M.snapshot_date.desc())
            ).scalars()
        }

    totals: dict[uuid.UUID, int] = {}
    for album_id, tracks, known, total in session.execute(
        select(
            Song.album_id, func.count(), func.count(Song.duration_ms), func.sum(Song.duration_ms)
        )
        .where(Song.album_id.in_(ids))
        .group_by(Song.album_id)
    ):
        track_count = by_id[album_id][0].track_count
        if total is not None and known == tracks and track_count in (None, tracks):
            totals[album_id] = int(total)  # complete tracklist only: a partial sum is not a total

    songs_by_album: dict[uuid.UUID, list[Song]] = {}
    if include_children:
        for song in session.execute(
            select(Song).where(Song.album_id.in_(ids)).order_by(Song.album_id, Song.track_number)
        ).scalars():
            songs_by_album.setdefault(song.album_id, []).append(song)

    out: list[AlbumComparisonItem] = []
    for album_id in ids:
        album, artist = by_id[album_id]
        base = dict(
            id=album.id,
            title=album.title,
            title_disambiguation=album.title_disambiguation,
            artist=ArtistRef(id=artist.id, name=artist.name, artist_type=artist.artist_type),
            release_type=album.release_type,
            release_date=album.release_date,
            track_count=album.track_count,
            total_duration_ms=totals.get(album_id),
            cover_image_url=album.cover_image_url,
            source_ids=SourceIds(
                musicbrainz_release_group_id=album.musicbrainz_release_group_id,
                musicbrainz_release_id=album.musicbrainz_release_id,
                spotify_album_id=album.spotify_album_id,
            ),
            metadata_last_updated_at=album.updated_at,
            spotify_metrics=_spotify_block(spotify_rows.get(album_id), now),
            youtube_metrics=_youtube_block(
                yt_enabled, primary_video.get(album_id), youtube_rows.get(album_id), now
            ),
        )
        if include_children:
            out.append(
                AlbumDetail(
                    **base,
                    songs=[
                        SongOut(
                            id=s.id,
                            track_number=s.track_number,
                            title=s.title,
                            duration_ms=s.duration_ms,
                            is_title_track=s.is_title_track,
                        )
                        for s in songs_by_album.get(album_id, [])
                    ],
                    album_videos=[
                        AlbumVideoOut(
                            id=v.id,
                            youtube_video_id=v.youtube_video_id,
                            video_role=v.video_role,
                            is_primary=v.is_primary,
                            availability_status=v.availability_status,
                            last_checked_at=v.last_checked_at,
                        )
                        for v in videos
                        if v.album_id == album_id
                    ],
                )
            )
        else:
            out.append(AlbumComparisonItem(**base))
    return out


def validate_release_month(value: str) -> date:
    year, month = value.split("-")
    return date(int(year), int(month), 1)
