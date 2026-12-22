"""Test helpers: mocked HTTP transports and synthetic catalog builders (test-only data)."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.db.models import Album, AlbumVideo, Artist, ExternalPlatformMetric, IngestionRun

Handler = Callable[[httpx.Request], httpx.Response]


class Recorder:
    """httpx.MockTransport handler that records requests and dispatches to a route function."""

    def __init__(self, route: Handler) -> None:
        self.route = route
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.route(request)

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self))


def no_sleep(_: float) -> None:
    return None


def mbid(n: int) -> str:
    """Deterministic synthetic MBID for tests."""
    return str(uuid.UUID(int=n))


def spid(n: int) -> str:
    """Deterministic synthetic 22-char Spotify ID for tests."""
    return f"TestSpotifyId{n:09d}"


def make_artist(session: Session, name: str = "Test Artist", **kw: Any) -> Artist:
    artist = Artist(name=name, **kw)
    session.add(artist)
    session.flush()
    return artist


def make_album(session: Session, artist: Artist, title: str = "Test Album", **kw: Any) -> Album:
    album = Album(artist_id=artist.id, title=title, **kw)
    session.add(album)
    session.flush()
    return album


def make_run(session: Session, source: str = "spotify", status: str = "succeeded") -> IngestionRun:
    now = datetime.now(UTC)
    run = IngestionRun(
        source_name=source,
        status=status,
        records_processed=1,
        started_at=now,
        finished_at=None if status == "running" else now,
    )
    session.add(run)
    session.flush()
    return run


def make_spotify_metric(
    session: Session,
    album: Album,
    run: IngestionRun,
    *,
    snapshot: date,
    popularity: int | None,
    followers: int | None = None,
    status: str | None = None,
    fetched_at: datetime | None = None,
) -> ExternalPlatformMetric:
    row = ExternalPlatformMetric(
        album_id=album.id,
        ingestion_run_id=run.id,
        platform="spotify",
        snapshot_date=snapshot,
        data_status=status or ("VALID" if popularity is not None else "UNAVAILABLE"),
        spotify_popularity=popularity,
        spotify_artist_followers=followers,
        fetched_at=fetched_at or datetime.combine(snapshot, datetime.min.time(), tzinfo=UTC),
    )
    session.add(row)
    session.flush()
    return row


def make_video(
    session: Session, album: Album, video_id: str = "abcdefghijk", **kw: Any
) -> AlbumVideo:
    video = AlbumVideo(
        album_id=album.id,
        youtube_video_id=video_id,
        video_role=kw.pop("video_role", "title_mv"),
        **kw,
    )
    session.add(video)
    session.flush()
    return video


def chart_report(storefront: str, pages: int, items: list[Any]) -> dict[str, Any]:
    """Counts-only summary of a fetched Apple Music chart (live test output, no credentials)."""
    ids = [i.album.id for i in items]
    with_upc = sum(1 for i in items if i.album.attributes and i.album.attributes.upc)
    return {
        "storefront": storefront,
        "pages": pages,
        "entries": len(items),
        "duplicate_ids": len(ids) - len(set(ids)),
        "upc_pct": round(100 * with_upc / len(items), 1) if items else None,
    }
