"""Catalog sync safety: tracklist guard, shared catalog lock, job status and CLI exit codes.

All MusicBrainz traffic is mocked and everything runs against the test database. CLI tests
replace settings, the session factory and the pipeline, so they can never reach the main DB.
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

from app import cli
from app.db.enums import IngestionStatus
from app.db.models import Album, IngestionRun, Song
from app.ingestion.album_catalog import AlbumCatalogIngestion
from app.ingestion.musicbrainz_pipeline import IngestionResult
from app.integrations.musicbrainz import MusicBrainzClient
from app.jobs import runner
from app.jobs.runner import (
    CATALOG_LOCK,
    EXIT_CODES,
    JobOutcome,
    JobStatus,
    _lock_key,
    advisory_lock,
    run_job,
)
from tests.conftest import make_settings
from tests.helpers import Recorder, no_sleep
from tests.integration.test_album_catalog import GROUP, RELEASES, release
from tests.integration.test_catalog import _store
from tests.unit.test_catalog_integrations import group_payload

pytestmark = pytest.mark.db
ENABLED = make_settings(scheduler_enabled_jobs="catalog_sync,album_catalog_sync")
OWN_EP = RELEASES[0]["release-group"]["id"]


def _mb(route_or_releases: Any) -> MusicBrainzClient:
    def route(request: httpx.Request) -> httpx.Response:
        if callable(route_or_releases):
            return route_or_releases(request)
        assert request.url.params["artist"] == GROUP
        return httpx.Response(
            200, json={"release-count": len(route_or_releases), "releases": route_or_releases}
        )

    return MusicBrainzClient(make_settings(), http_client=Recorder(route).client(), sleep=no_sleep)


def _ingest(factory: sessionmaker[Session], source: Any) -> Any:
    return AlbumCatalogIngestion(_mb(source), factory, ["album", "ep"]).run()


def _own_ep(session: Session) -> tuple[int | None, list[str]]:
    session.expire_all()
    album = session.execute(
        select(Album).where(Album.musicbrainz_release_group_id == OWN_EP)
    ).scalar_one()
    songs = session.execute(
        select(Song.title).where(Song.album_id == album.id).order_by(Song.track_number)
    ).scalars()
    return album.track_count, list(songs)


def _with_media(media: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """RELEASES, with the representative release of "Own EP" carrying `media` instead."""
    first = release(1, 1, date="2024-01-02", title="Own EP")
    first["media"] = media
    return [first, *RELEASES[1:]]


@pytest.fixture
def stored(factory: sessionmaker[Session], session: Session) -> Session:
    _store(factory, group_payload())
    _ingest(factory, RELEASES)
    assert _own_ep(session) == (2, ["One", "Two"])
    return session


# --- 1. tracklist guard ----------------------------------------------------------------------


def test_normal_tracklist_updates_songs_in_place(
    factory: sessionmaker[Session], stored: Session
) -> None:
    renamed = _with_media(
        [
            {
                "position": 1,
                "track-count": 2,
                "tracks": [
                    {"title": "One (Remastered)", "position": 1},
                    {"title": "Two", "position": 2},
                ],
            }
        ]
    )
    assert _ingest(factory, renamed).status == IngestionStatus.SUCCEEDED
    assert _own_ep(stored) == (2, ["One (Remastered)", "Two"])


def test_valid_empty_tracklist_keeps_stored_songs(
    factory: sessionmaker[Session], stored: Session, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING, logger="app.ingestion.resolution")
    _ingest(factory, _with_media([{"position": 1, "track-count": 0, "tracks": []}]))
    assert _own_ep(stored) == (2, ["One", "Two"])  # songs and track_count untouched
    (record,) = [r for r in caplog.records if r.getMessage().startswith("tracklist not applied")]
    assert "source tracklist is empty" in record.getMessage()
    assert record.songs_kept == 2  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    ("media", "reason"),
    [
        ([], "release has no media"),
        ([{"position": 1, "track-count": 2, "tracks": []}], "medium 1 lists 0 of 2 tracks"),
        (
            [{"position": 1, "track-count": 2, "tracks": [{"title": "One", "position": 1}]}],
            "medium 1 lists 1 of 2 tracks",
        ),
    ],
    ids=["no-media", "tracks-missing", "tracks-truncated"],
)
def test_incomplete_tracklist_never_deletes(
    factory: sessionmaker[Session],
    stored: Session,
    caplog: pytest.LogCaptureFixture,
    media: list[dict[str, Any]],
    reason: str,
) -> None:
    caplog.set_level(logging.WARNING, logger="app.ingestion.resolution")
    _ingest(factory, _with_media(media))
    assert _own_ep(stored) == (2, ["One", "Two"])
    assert any(reason in r.getMessage() for r in caplog.records)


def test_failed_fetch_never_deletes(factory: sessionmaker[Session], stored: Session) -> None:
    result = _ingest(factory, lambda _: httpx.Response(503))
    assert result.status == IngestionStatus.FAILED
    assert _own_ep(stored) == (2, ["One", "Two"])


def test_invalid_tracklist_never_deletes(factory: sessionmaker[Session], stored: Session) -> None:
    untitled = _with_media(
        [{"position": 1, "track-count": 1, "tracks": [{"title": " ", "position": 1}]}]
    )
    result = _ingest(factory, untitled)
    assert result.status == IngestionStatus.PARTIAL  # that album failed, the other one stored
    assert _own_ep(stored) == (2, ["One", "Two"])


def test_track_removed_from_complete_tracklist_is_deleted_and_logged(
    factory: sessionmaker[Session], stored: Session, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="app.ingestion.resolution")
    shorter = _with_media(
        [{"position": 1, "track-count": 1, "tracks": [{"title": "One", "position": 1}]}]
    )
    _ingest(factory, shorter)
    assert _own_ep(stored) == (1, ["One"])
    (record,) = [r for r in caplog.records if r.getMessage().startswith("songs removed")]
    assert record.removed_positions == [2]  # type: ignore[attr-defined]


def test_album_without_tracks_is_stored_as_empty(
    factory: sessionmaker[Session], session: Session
) -> None:
    _store(factory, group_payload())
    _ingest(factory, _with_media([{"position": 1, "track-count": 0, "tracks": []}]))
    assert _own_ep(session) == (0, [])  # a real "no tracks" album, distinct from unknown


# --- 2. shared catalog lock ------------------------------------------------------------------


def _lock_free(factory: sessionmaker[Session]) -> bool:
    with advisory_lock(factory, CATALOG_LOCK) as acquired:
        return acquired


class _BlockingClient:
    """Stands in for MusicBrainz: blocks inside the album job until released."""

    def __init__(self) -> None:
        self.entered = threading.Event()
        self.go = threading.Event()

    def iter_artist_releases(self, mbid: str, types: list[str]) -> Iterator[Any]:
        self.entered.set()
        assert self.go.wait(10)
        return iter(())


class _Unused:
    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"MusicBrainz must not be called while locked ({name})")


def test_catalog_jobs_share_one_lock() -> None:
    for name in ("musicbrainz_sync", "catalog_sync", "album_catalog_sync", "spotify_catalog_sync"):
        assert runner.JOBS[name].lock == CATALOG_LOCK


def test_two_catalog_jobs_never_run_together(factory: sessionmaker[Session]) -> None:
    _store(factory, group_payload())
    client = _BlockingClient()
    outcomes: list[JobOutcome] = []
    worker = threading.Thread(
        target=lambda: outcomes.append(
            run_job("album_catalog_sync", ENABLED, factory, clients={"musicbrainz": client})
        )
    )
    worker.start()
    try:
        assert client.entered.wait(10)
        second = run_job("catalog_sync", ENABLED, factory, clients={"musicbrainz": _Unused()})
    finally:
        client.go.set()
        worker.join(10)
    assert second.status == JobStatus.SKIPPED
    assert second.detail == {"reason": "already running", "lock": CATALOG_LOCK}
    assert [o.status for o in outcomes] == [JobStatus.SUCCEEDED]
    assert _lock_free(factory)


@pytest.fixture
def cli_env(monkeypatch: pytest.MonkeyPatch, factory: sessionmaker[Session]) -> None:
    monkeypatch.setattr(cli, "get_settings", lambda: ENABLED)
    monkeypatch.setattr(cli, "make_session_factory", lambda: factory)
    monkeypatch.setattr("app.integrations.musicbrainz.MusicBrainzClient", lambda *_: _Closable())


class _Closable(_Unused):
    def close(self) -> None:
        pass


def _fake_pipeline(monkeypatch: pytest.MonkeyPatch, path: str, run: Any) -> None:
    class Fake:
        def __init__(self, *_: Any, **__: Any) -> None:
            pass

        def run(self, *_: Any, **__: Any) -> Any:
            return run()

    monkeypatch.setattr(path, Fake)


@pytest.mark.usefixtures("cli_env")
@pytest.mark.parametrize(
    ("argv", "pipeline"),
    [
        (["ingest", "catalog"], "app.ingestion.catalog_pipeline.CatalogImport"),
        (["ingest", "albums"], "app.ingestion.album_catalog.AlbumCatalogIngestion"),
    ],
)
def test_manual_ingest_skips_while_a_job_holds_the_lock(
    monkeypatch: pytest.MonkeyPatch,
    factory: sessionmaker[Session],
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    pipeline: str,
) -> None:
    _fake_pipeline(monkeypatch, pipeline, lambda: pytest.fail("ran while the lock was held"))
    with advisory_lock(factory, CATALOG_LOCK) as acquired:  # what a running job holds
        assert acquired
        assert cli.main(argv) == EXIT_CODES[JobStatus.SKIPPED] == 4
    out = json.loads(capsys.readouterr().out)
    assert out == {"status": "skipped", "reason": "already running", "lock": CATALOG_LOCK}


@pytest.mark.usefixtures("cli_env")
def test_job_skips_while_manual_ingest_runs(
    monkeypatch: pytest.MonkeyPatch, factory: sessionmaker[Session]
) -> None:
    seen: list[JobOutcome] = []

    def run() -> IngestionResult:
        seen.append(run_job("album_catalog_sync", ENABLED, factory))  # scheduler fires mid-run
        return IngestionResult("run", IngestionStatus.SUCCEEDED, 1, 0)

    _fake_pipeline(monkeypatch, "app.ingestion.catalog_pipeline.CatalogImport", run)
    assert cli.main(["ingest", "catalog"]) == 0
    assert [(o.status, o.detail["lock"]) for o in seen] == [(JobStatus.SKIPPED, CATALOG_LOCK)]
    assert _lock_free(factory)


class _Crashing:
    def __init__(self, exc: BaseException) -> None:
        self.exc = exc

    def iter_artist_releases(self, mbid: str, types: list[str]) -> Iterator[Any]:
        raise self.exc


def test_lock_is_released_after_failure_and_interrupt(factory: sessionmaker[Session]) -> None:
    _store(factory, group_payload())
    failed = run_job(
        "album_catalog_sync",
        ENABLED,
        factory,
        clients={"musicbrainz": _Crashing(RuntimeError("boom"))},
    )
    assert failed.status == JobStatus.FAILED
    assert _lock_free(factory)
    with pytest.raises(KeyboardInterrupt):  # Ctrl+C / Task Scheduler "End task" in-process
        run_job(
            "album_catalog_sync",
            ENABLED,
            factory,
            clients={"musicbrainz": _Crashing(KeyboardInterrupt())},
        )
    assert _lock_free(factory)


def test_lock_dies_with_its_connection(factory: sessionmaker[Session]) -> None:
    holder = factory()
    assert holder.execute(
        text("SELECT pg_try_advisory_lock(:k)"), {"k": _lock_key(CATALOG_LOCK)}
    ).scalar_one()
    assert not _lock_free(factory)
    holder.connection().invalidate()  # what a killed process does: the connection drops
    holder.close()
    assert _lock_free(factory)


# --- 3. status and exit codes ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (JobStatus.SUCCEEDED, 0),
        (JobStatus.FAILED, 1),
        (JobStatus.PARTIAL, 3),
        (JobStatus.SKIPPED, 4),
        (JobStatus.BLOCKED, 5),
    ],
)
def test_jobs_run_exit_code_per_status(
    monkeypatch: pytest.MonkeyPatch,
    cli_env: None,
    capsys: pytest.CaptureFixture[str],
    status: JobStatus,
    code: int,
) -> None:
    monkeypatch.setattr(runner, "run_job", lambda name, *_, **__: JobOutcome(name, status, {}))
    assert cli.main(["jobs", "run", "catalog_sync"]) == code
    assert json.loads(capsys.readouterr().out)["status"] == status.value


def test_every_status_has_a_distinct_exit_code() -> None:
    assert set(EXIT_CODES) == set(JobStatus)
    assert len(set(EXIT_CODES.values())) == len(JobStatus)
    assert 2 not in EXIT_CODES.values()  # argparse usage error


@pytest.mark.usefixtures("cli_env")
@pytest.mark.parametrize(
    ("ingestion", "code"),
    [(IngestionStatus.SUCCEEDED, 0), (IngestionStatus.PARTIAL, 3), (IngestionStatus.FAILED, 1)],
)
def test_manual_ingest_exit_code_per_status(
    monkeypatch: pytest.MonkeyPatch, ingestion: IngestionStatus, code: int
) -> None:
    _fake_pipeline(
        monkeypatch,
        "app.ingestion.album_catalog.AlbumCatalogIngestion",
        lambda: IngestionResult("run", ingestion, 1, 1),
    )
    assert cli.main(["ingest", "albums"]) == code


def test_partial_run_is_reported_as_partial(
    factory: sessionmaker[Session], session: Session
) -> None:
    _store(factory, group_payload())
    bad = release(7, 6, title="Broken EP")
    bad["media"][0]["tracks"][0]["title"] = " "
    out = run_job(
        "album_catalog_sync", ENABLED, factory, clients={"musicbrainz": _mb([*RELEASES, bad])}
    )
    assert out.status == JobStatus.PARTIAL
    assert out.detail["ingestion_status"] == "partial" and out.detail["failed"] == 1
    assert session.execute(select(IngestionRun.status)).scalar_one() == "partial"


class _SearchDown:
    def search_artists(self, *_: Any, **__: Any) -> Any:
        raise RuntimeError("MusicBrainz down")


def test_failed_job_does_not_hide_the_next_one(
    factory: sessionmaker[Session], session: Session
) -> None:
    _store(factory, group_payload())
    first = run_job("catalog_sync", ENABLED, factory, clients={"musicbrainz": _SearchDown()})
    second = run_job("album_catalog_sync", ENABLED, factory, clients={"musicbrainz": _mb(RELEASES)})
    assert (first.status, second.status) == (JobStatus.FAILED, JobStatus.SUCCEEDED)
    assert second.detail["albums"] == 2
    runs = session.execute(
        select(IngestionRun.status, IngestionRun.error_summary).order_by(IngestionRun.started_at)
    ).all()
    assert [r.status for r in runs] == ["failed", "succeeded"]
    assert "MusicBrainz down" in (runs[0].error_summary or "")
