"""Pipelines end-to-end against mocked APIs + real DB: idempotency, partial failure, provenance."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Album, Artist, ExternalPlatformMetric, IngestionRun, Song
from app.ingestion.musicbrainz_pipeline import MusicBrainzIngestion
from app.ingestion.retention import apply_youtube_retention
from app.ingestion.spotify_pipeline import SpotifySnapshotIngestion, link_spotify_album
from app.integrations.musicbrainz import MusicBrainzClient
from app.integrations.spotify import SpotifyClient
from tests.conftest import make_settings
from tests.helpers import (
    Recorder,
    make_album,
    make_artist,
    make_run,
    make_video,
    mbid,
    no_sleep,
    spid,
)

pytestmark = pytest.mark.db

ARTIST = mbid(1)
RG_OK, RG_BROKEN, RG_COMPILATION = mbid(10), mbid(11), mbid(12)
REL_A, REL_B = mbid(20), mbid(21)


class FakeMusicBrainz:
    """Synthetic MusicBrainz responses (test-only identifiers and titles)."""

    def __init__(self) -> None:
        self.fail_release_group = True

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith(f"/artist/{ARTIST}"):
            return httpx.Response(
                200,
                json={
                    "id": ARTIST,
                    "name": "  Test   Group ",
                    "type": "Group",
                    "relations": [
                        {
                            "type": "free streaming",
                            "url": {"resource": f"https://open.spotify.com/artist/{spid(1)}"},
                        }
                    ],
                },
            )
        if path.endswith("/release-group"):
            return httpx.Response(
                200,
                json={
                    "release-group-count": 3,
                    "release-groups": [
                        {
                            "id": RG_OK,
                            "title": "Test Mini Album",
                            "primary-type": "EP",
                            "secondary-types": [],
                            "first-release-date": "2024-03-04",
                            "artist-credit": [{"artist": {"id": ARTIST, "name": "Test Group"}}],
                        },
                        {
                            "id": RG_BROKEN,
                            "title": "Broken",
                            "primary-type": "Album",
                            "first-release-date": "2024",
                            "artist-credit": [{"artist": {"id": ARTIST, "name": "Test Group"}}],
                        },
                        {
                            "id": RG_COMPILATION,
                            "title": "Best Of",
                            "primary-type": "Album",
                            "secondary-types": ["Compilation"],
                        },
                    ],
                },
            )
        if path.endswith("/release"):
            rg = request.url.params["release-group"]
            if rg == RG_BROKEN and self.fail_release_group:
                return httpx.Response(500)
            if rg == RG_BROKEN:
                return httpx.Response(200, json={"release-count": 0, "releases": []})
            return httpx.Response(
                200,
                json={
                    "release-count": 2,
                    "releases": [
                        {
                            "id": REL_B,
                            "title": "Test Mini Album",
                            "date": "2024-03-04",
                            "media": [{"track-count": 2}],
                        },
                        {
                            "id": REL_A,
                            "title": "Test Mini Album",
                            "date": "2024-03-04",
                            "media": [{"track-count": 3}],
                        },
                    ],
                },
            )
        if path.endswith(f"/release/{REL_A}"):
            return httpx.Response(
                200,
                json={
                    "id": REL_A,
                    "title": "Test Mini Album",
                    "relations": [
                        {"url": {"resource": f"https://open.spotify.com/album/{spid(2)}"}}
                    ],
                    "media": [
                        {
                            "position": 1,
                            "track-count": 2,
                            "tracks": [
                                {
                                    "position": 1,
                                    "title": "Intro",
                                    "length": 60000,
                                    "recording": {"id": mbid(31)},
                                },
                                {
                                    "position": 2,
                                    "title": "Title Song",
                                    "length": 200000,
                                    "recording": {"id": mbid(32)},
                                },
                            ],
                        },
                        {
                            "position": 2,
                            "track-count": 1,
                            "tracks": [
                                {
                                    "position": 1,
                                    "title": "Bonus",
                                    "recording": {"id": mbid(33), "length": 180000},
                                },
                            ],
                        },
                    ],
                },
            )
        return httpx.Response(404)


def _mb_ingestion(factory: sessionmaker[Session], fake: FakeMusicBrainz) -> MusicBrainzIngestion:
    client = MusicBrainzClient(
        make_settings(http_max_retries=0), http_client=Recorder(fake).client(), sleep=no_sleep
    )
    return MusicBrainzIngestion(client, factory, ["album", "ep"])


def test_musicbrainz_pipeline_normalizes_resolves_and_records_partial_failure(
    factory: sessionmaker[Session], session: Session
) -> None:
    result = _mb_ingestion(factory, FakeMusicBrainz()).run([ARTIST])
    assert result.status.value == "partial"  # RG_BROKEN failed, others persisted
    assert (result.processed, result.failed, result.skipped) == (2, 1, 1)

    artist = session.execute(select(Artist)).scalar_one()
    assert artist.name == "Test Group"  # whitespace normalized
    assert artist.artist_type == "group"
    assert artist.spotify_artist_id == spid(1)

    album = session.execute(select(Album)).scalar_one()
    assert album.musicbrainz_release_group_id == RG_OK
    assert album.musicbrainz_release_id == REL_A  # same date, more tracks wins
    assert album.release_type == "ep"
    assert str(album.release_date) == "2024-03-04"
    assert album.track_count == 3
    assert album.version_count is None  # never derived/invented
    assert album.spotify_album_id == spid(2)

    songs = session.execute(select(Song).order_by(Song.track_number)).scalars().all()
    assert [(s.track_number, s.title, s.duration_ms) for s in songs] == [
        (1, "Intro", 60000),
        (2, "Title Song", 200000),
        (3, "Bonus", 180000),
    ]
    assert all(s.is_title_track is None for s in songs)

    run = session.execute(select(IngestionRun)).scalar_one()
    assert (run.source_name, run.status, run.records_processed) == ("musicbrainz", "partial", 2)
    assert run.finished_at is not None and "release group" in (run.error_summary or "")


def test_musicbrainz_pipeline_is_idempotent(
    factory: sessionmaker[Session], session: Session
) -> None:
    fake = FakeMusicBrainz()
    fake.fail_release_group = False
    first = _mb_ingestion(factory, fake).run([ARTIST])
    second = _mb_ingestion(factory, fake).run([ARTIST, ARTIST])  # duplicates in input too
    assert first.status.value == second.status.value == "succeeded"
    counts = [
        session.execute(select(func.count()).select_from(m)).scalar_one()
        for m in (Artist, Album, Song)
    ]
    assert counts == [1, 1, 3]
    assert session.execute(select(func.count()).select_from(IngestionRun)).scalar_one() == 2


def test_musicbrainz_invalid_mbid_is_recorded_not_crashing(factory: sessionmaker[Session]) -> None:
    result = _mb_ingestion(factory, FakeMusicBrainz()).run(["not-an-mbid"])
    assert result.status.value == "failed"
    assert result.failed == 1


# -- Spotify -----------------------------------------------------------------------------------
def _spotify_route(popularity: int | None, followers: int | None, album_missing: bool = False):  # type: ignore[no-untyped-def]
    def route(request: httpx.Request) -> httpx.Response:
        if request.url.host == "accounts.spotify.com":
            return httpx.Response(
                200, json={"access_token": "t", "token_type": "Bearer", "expires_in": 3600}
            )
        if "/albums/" in request.url.path:
            if album_missing:
                return httpx.Response(404)
            body = {
                "id": spid(2),
                "name": "Test Mini Album",
                "total_tracks": 3,
                "images": [
                    {"url": "https://img.test/s.jpg", "width": 64, "height": 64},
                    {"url": "https://img.test/l.jpg", "width": 640, "height": 640},
                ],
            }
            if popularity is not None:
                body["popularity"] = popularity
            return httpx.Response(200, json=body)
        body = {"id": spid(1), "name": "Test Group"}
        if followers is not None:
            body["followers"] = {"total": followers}
        return httpx.Response(200, json=body)

    return route


def _seed_linked_album(session: Session) -> Album:
    artist = make_artist(session, "Test Group", spotify_artist_id=spid(1))
    album = make_album(session, artist, "Test Mini Album", spotify_album_id=spid(2))
    session.commit()
    return album


def _spotify(factory: sessionmaker[Session], route, now: datetime) -> SpotifySnapshotIngestion:  # type: ignore[no-untyped-def]
    client = SpotifyClient(make_settings(), http_client=Recorder(route).client(), sleep=no_sleep)
    return SpotifySnapshotIngestion(client, factory, now=lambda: now)


def test_spotify_snapshot_upserts_once_per_day(
    factory: sessionmaker[Session], session: Session
) -> None:
    album = _seed_linked_album(session)
    now = datetime(2026, 12, 9, 10, tzinfo=UTC)
    assert _spotify(factory, _spotify_route(55, 1000), now).run().status.value == "succeeded"
    assert (
        _spotify(factory, _spotify_route(57, 1001), now + timedelta(hours=2)).run().processed == 1
    )
    rows = session.execute(select(ExternalPlatformMetric)).scalars().all()
    assert len(rows) == 1
    assert (rows[0].spotify_popularity, rows[0].spotify_artist_followers, rows[0].data_status) == (
        57,
        1001,
        "VALID",
    )
    assert rows[0].expires_at is None and rows[0].album_video_id is None
    session.refresh(album)
    assert album.cover_image_url == "https://img.test/l.jpg"


def test_spotify_missing_popularity_is_stored_as_null_unavailable(
    factory: sessionmaker[Session], session: Session
) -> None:
    _seed_linked_album(session)
    _spotify(factory, _spotify_route(None, None), datetime(2026, 12, 9, tzinfo=UTC)).run()
    row = session.execute(select(ExternalPlatformMetric)).scalar_one()
    assert row.spotify_popularity is None and row.spotify_artist_followers is None
    assert row.data_status == "UNAVAILABLE"


def test_spotify_album_404_is_unavailable_not_failure(
    factory: sessionmaker[Session], session: Session
) -> None:
    _seed_linked_album(session)
    result = _spotify(
        factory, _spotify_route(50, 10, album_missing=True), datetime(2026, 12, 9, tzinfo=UTC)
    ).run()
    assert result.status.value == "succeeded"
    row = session.execute(select(ExternalPlatformMetric)).scalar_one()
    assert row.data_status == "UNAVAILABLE" and row.spotify_popularity is None


def test_spotify_api_error_marks_run_failed_and_stores_nothing(
    factory: sessionmaker[Session], session: Session
) -> None:
    _seed_linked_album(session)

    def route(request: httpx.Request) -> httpx.Response:
        if request.url.host == "accounts.spotify.com":
            return httpx.Response(
                200, json={"access_token": "t", "token_type": "Bearer", "expires_in": 3600}
            )
        return httpx.Response(500)

    client = SpotifyClient(
        make_settings(http_max_retries=0), http_client=Recorder(route).client(), sleep=no_sleep
    )
    result = SpotifySnapshotIngestion(client, factory).run()
    assert result.status.value == "failed"
    assert (
        session.execute(select(func.count()).select_from(ExternalPlatformMetric)).scalar_one() == 0
    )


def test_link_spotify_album_validates_and_prevents_duplicates(session: Session) -> None:
    artist = make_artist(session)
    a1, a2 = make_album(session, artist, "A1"), make_album(session, artist, "A2")
    link_spotify_album(session, a1.id, spid(5))
    with pytest.raises(ValueError, match="already linked"):
        link_spotify_album(session, a2.id, spid(5))
    with pytest.raises(ValueError, match="22-character"):
        link_spotify_album(session, a2.id, "short")


# -- YouTube retention (logic only; the job itself is compliance-gated) --------------------------
def test_youtube_retention_marks_stale_and_deletes_expired(session: Session) -> None:
    album = make_album(session, make_artist(session))
    video = make_video(session, album, "fffffffffff")
    run = make_run(session, "youtube")
    now = datetime(2026, 12, 9, tzinfo=UTC)

    def add(age_days: int) -> None:
        fetched = now - timedelta(days=age_days)
        session.add(
            ExternalPlatformMetric(
                album_id=album.id,
                album_video_id=video.id,
                ingestion_run_id=run.id,
                platform="youtube",
                snapshot_date=fetched.date(),
                data_status="VALID",
                youtube_view_count=1,
                fetched_at=fetched,
                expires_at=fetched + timedelta(days=30),
            )
        )

    for age in (1, 8, 30, 31):
        add(age)
    session.commit()

    dry = apply_youtube_retention(session, now)
    assert (dry.marked_stale, dry.deleted_expired, dry.dry_run) == (1, 2, True)
    assert (
        session.execute(select(func.count()).select_from(ExternalPlatformMetric)).scalar_one() == 4
    )

    real = apply_youtube_retention(session, now, dry_run=False)
    session.commit()
    assert (real.marked_stale, real.deleted_expired) == (1, 2)
    statuses = sorted(session.execute(select(ExternalPlatformMetric.data_status)).scalars())
    assert statuses == ["STALE", "VALID"]
