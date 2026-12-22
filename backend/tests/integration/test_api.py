"""REST API contract tests (health, albums, compare, monthly rankings) on the real test DB."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_session, settings_dep
from app.core.config import Settings
from app.db.models import Album, MonthlyRanking, RankingRun, Song
from app.main import create_app
from tests.conftest import make_settings
from tests.helpers import make_album, make_artist, make_run, make_spotify_metric, make_video

pytestmark = pytest.mark.db


def _client(factory: sessionmaker[Session], settings: Settings) -> TestClient:
    app = create_app(settings)

    def session_dep() -> Iterator[Session]:
        with factory() as s:
            yield s

    app.dependency_overrides[get_session] = session_dep
    app.dependency_overrides[settings_dep] = lambda: settings
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def client(factory: sessionmaker[Session]) -> TestClient:
    return _client(factory, make_settings())


@pytest.fixture
def catalog(session: Session) -> dict[str, Any]:
    """Synthetic catalog for API tests (test-only names)."""
    alpha = make_artist(session, "Alpha Test Group")
    beta = make_artist(session, "Beta Test Soloist")
    albums = {
        "a1": make_album(
            session,
            alpha,
            "First Light",
            release_date=date(2024, 3, 4),
            track_count=5,
            release_type="ep",
            musicbrainz_release_group_id=str(uuid.UUID(int=1)),
        ),
        "a2": make_album(
            session, alpha, "Second_Wave 100%", release_date=date(2025, 6, 1), track_count=10
        ),
        "b1": make_album(session, beta, "Solo Debut", release_date=date(2025, 6, 20)),
        "b2": make_album(session, beta, "Undated Single"),
    }
    run = make_run(session)
    today = datetime.now(UTC).date()
    make_spotify_metric(
        session,
        albums["a1"],
        run,
        snapshot=today - timedelta(days=1),
        popularity=40,
        followers=1000,
        fetched_at=datetime.now(UTC) - timedelta(days=1),
    )
    make_spotify_metric(
        session,
        albums["a1"],
        run,
        snapshot=today,
        popularity=42,
        followers=1100,
        fetched_at=datetime.now(UTC),
    )
    make_spotify_metric(
        session, albums["a2"], run, snapshot=today, popularity=70, fetched_at=datetime.now(UTC)
    )
    make_spotify_metric(
        session, albums["b1"], run, snapshot=today, popularity=None, fetched_at=datetime.now(UTC)
    )
    make_video(session, albums["a1"], "ggggggggggg", is_primary=True)
    session.commit()
    return {"albums": albums, "artists": {"alpha": alpha, "beta": beta}}


# -- health ------------------------------------------------------------------------------------
def test_health_ok_reports_db_and_integrations(client: TestClient, session: Session) -> None:
    make_run(session, "musicbrainz")
    session.commit()
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok" and body["database"]["status"] == "ok"
    assert body["last_successful_ingestion_at"]["musicbrainz"] is not None
    assert body["last_successful_ingestion_at"]["youtube"] is None
    assert body["integrations"]["youtube"] == "DISABLED_PENDING_COMPLIANCE"
    assert res.headers["X-Request-ID"]


def test_health_degraded_when_db_down() -> None:
    bad = create_engine(
        "postgresql+psycopg://nobody:x@localhost:1/none", connect_args={"connect_timeout": 1}
    )
    res = _client(sessionmaker(bind=bad), make_settings()).get("/api/v1/health")
    assert res.status_code == 503
    body = res.json()
    assert body["status"] == "degraded" and body["database"]["status"] == "unavailable"
    assert "nobody" not in res.text  # no connection details leaked


# -- list --------------------------------------------------------------------------------------
def test_list_albums_default_sort_and_pagination(
    client: TestClient, catalog: dict[str, Any]
) -> None:
    res = client.get("/api/v1/albums", params={"limit": 2})
    body = res.json()
    assert res.status_code == 200
    assert (body["page"], body["limit"], body["total_items"], body["total_pages"]) == (1, 2, 4, 2)
    assert [i["title"] for i in body["items"]] == ["Solo Debut", "Second_Wave 100%"]
    page2 = client.get("/api/v1/albums", params={"limit": 2, "page": 2}).json()
    assert [i["title"] for i in page2["items"]] == [
        "First Light",
        "Undated Single",
    ]  # NULL dates last


def test_search_matches_title_or_artist_and_escapes_wildcards(
    client: TestClient, catalog: dict[str, Any]
) -> None:
    # "solo" matches the title "Solo Debut" and the artist "Beta Test Soloist" (case-insensitive)
    solo = {
        i["title"] for i in client.get("/api/v1/albums", params={"search": "solo"}).json()["items"]
    }
    assert solo == {"Solo Debut", "Undated Single"}
    titles = {
        i["title"]
        for i in client.get("/api/v1/albums", params={"search": "beta test"}).json()["items"]
    }
    assert titles == {"Solo Debut", "Undated Single"}
    assert [
        i["title"] for i in client.get("/api/v1/albums", params={"search": "100%"}).json()["items"]
    ] == ["Second_Wave 100%"]
    assert client.get("/api/v1/albums", params={"search": "_"}).json()["total_items"] == 1
    assert client.get("/api/v1/albums", params={"search": "zzz"}).json()["items"] == []


def test_filters_and_popularity_sort(client: TestClient, catalog: dict[str, Any]) -> None:
    alpha = catalog["artists"]["alpha"]
    assert (
        client.get("/api/v1/albums", params={"artist_id": str(alpha.id)}).json()["total_items"] == 2
    )
    assert client.get("/api/v1/albums", params={"release_year": 2025}).json()["total_items"] == 2
    assert (
        client.get("/api/v1/albums", params={"release_month": "2025-06"}).json()["total_items"] == 2
    )
    items = client.get("/api/v1/albums", params={"sort_by": "spotify_popularity"}).json()["items"]
    assert [(i["title"], i["spotify_popularity"]) for i in items[:2]] == [
        ("Second_Wave 100%", 70),
        ("First Light", 42),
    ]
    assert all(i["spotify_popularity"] is None for i in items[2:])  # missing is null, sorted last


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"page": 0},
        {"release_month": "2025-13"},
        {"sort_by": "sales"},
        {"artist_id": "nope"},
        {"order": "up"},
    ],
)
def test_list_validation_errors_use_standard_format(
    client: TestClient, params: dict[str, Any]
) -> None:
    res = client.get("/api/v1/albums", params=params)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"


# -- detail ------------------------------------------------------------------------------------
def test_album_detail(client: TestClient, catalog: dict[str, Any]) -> None:
    a1: Album = catalog["albums"]["a1"]
    body = client.get(f"/api/v1/albums/{a1.id}").json()
    assert body["title"] == "First Light"
    assert body["artist"]["name"] == "Alpha Test Group"
    sp = body["spotify_metrics"]
    assert (sp["popularity"], sp["artist_followers"], sp["data_status"]) == (42, 1100, "VALID")
    assert "not an actual stream count" in sp["disclaimer"]
    yt = body["youtube_metrics"]
    assert yt["integration_status"] == "DISABLED_PENDING_COMPLIANCE"
    assert yt["view_count"] is None and yt["data_status"] == "UNAVAILABLE"
    assert body["album_videos"][0]["youtube_video_id"] == "ggggggggggg"
    assert body["source_ids"]["musicbrainz_release_group_id"] == str(uuid.UUID(int=1))


def test_album_detail_404_and_422(client: TestClient) -> None:
    res = client.get(f"/api/v1/albums/{uuid.uuid4()}")
    assert res.status_code == 404 and res.json()["error"]["code"] == "NOT_FOUND"
    assert client.get("/api/v1/albums/not-a-uuid").status_code == 422


def test_stale_spotify_snapshot_is_reported_stale(client: TestClient, session: Session) -> None:
    album = make_album(session, make_artist(session))
    old = datetime.now(UTC) - timedelta(days=10)
    make_spotify_metric(
        session, album, make_run(session), snapshot=old.date(), popularity=30, fetched_at=old
    )
    session.commit()
    assert (
        client.get(f"/api/v1/albums/{album.id}").json()["spotify_metrics"]["data_status"] == "STALE"
    )


# -- compare -----------------------------------------------------------------------------------
@pytest.mark.parametrize("n", [2, 3, 4])
def test_compare_2_to_4_albums_preserves_order(
    client: TestClient, catalog: dict[str, Any], n: int
) -> None:
    ids = [str(a.id) for a in list(catalog["albums"].values())[:n]][::-1]
    res = client.post("/api/v1/albums/compare", json={"album_ids": ids})
    assert res.status_code == 200
    body = res.json()
    assert [a["id"] for a in body["albums"]] == ids
    assert "songs" not in body["albums"][0]


def test_compare_missing_metrics_are_null_not_zero(
    client: TestClient, catalog: dict[str, Any]
) -> None:
    ids = [str(catalog["albums"]["b1"].id), str(catalog["albums"]["b2"].id)]
    albums = client.post("/api/v1/albums/compare", json={"album_ids": ids}).json()["albums"]
    b1, b2 = albums
    assert (
        b1["spotify_metrics"]["popularity"] is None
        and b1["spotify_metrics"]["data_status"] == "UNAVAILABLE"
    )
    assert b2["spotify_metrics"]["last_updated_at"] is None and b2["track_count"] is None
    assert b2["release_date"] is None


def test_compare_total_duration_only_for_a_complete_tracklist(
    client: TestClient, session: Session
) -> None:
    artist = make_artist(session, "Duration Test Group")
    full = make_album(session, artist, "Full", track_count=2)
    gap = make_album(session, artist, "One Unknown", track_count=2)
    short = make_album(session, artist, "Tracklist Incomplete", track_count=3)
    for album, durations in ((full, [180_000, 200_500]), (gap, [180_000, None]),
                             (short, [100_000, 100_000])):  # fmt: skip
        for n, ms in enumerate(durations, 1):
            session.add(Song(album_id=album.id, title=f"T{n}", track_number=n, duration_ms=ms))
    session.commit()
    ids = [str(a.id) for a in (full, gap, short)]
    albums = client.post("/api/v1/albums/compare", json={"album_ids": ids}).json()["albums"]
    assert [a["total_duration_ms"] for a in albums] == [380_500, None, None]  # never partial


@pytest.mark.parametrize(
    "payload",
    [
        {"album_ids": [str(uuid.uuid4())]},
        {"album_ids": [str(uuid.uuid4()) for _ in range(5)]},
        {"album_ids": ["11111111-1111-1111-1111-111111111111"] * 2},
        {"album_ids": ["not-a-uuid", str(uuid.uuid4())]},
        {"album_ids": []},
        {},
        {"album_ids": [str(uuid.uuid4()), str(uuid.uuid4())], "extra": 1},
    ],
)
def test_compare_validation(client: TestClient, payload: dict[str, Any]) -> None:
    res = client.post("/api/v1/albums/compare", json=payload)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_compare_reports_all_missing_ids(client: TestClient, catalog: dict[str, Any]) -> None:
    missing = [str(uuid.uuid4()), str(uuid.uuid4())]
    res = client.post(
        "/api/v1/albums/compare", json={"album_ids": [str(catalog["albums"]["a1"].id), *missing]}
    )
    assert res.status_code == 404
    err = res.json()["error"]
    assert err["code"] == "NOT_FOUND"
    assert sorted(err["details"]["missing_album_ids"]) == sorted(missing)


def test_unhandled_errors_do_not_leak_internals(factory: sessionmaker[Session]) -> None:
    app = create_app(make_settings())

    def broken() -> Iterator[Session]:
        raise RuntimeError("secret connection string postgresql://user:pw@host")
        yield  # pragma: no cover

    app.dependency_overrides[get_session] = broken
    res = TestClient(app, raise_server_exceptions=False).get("/api/v1/albums")
    assert res.status_code == 500
    assert res.json()["error"] == {
        "code": "INTERNAL_ERROR",
        "message": "An unexpected error occurred",
        "details": None,
    }
    assert "secret" not in res.text


def test_rate_limit_returns_standard_error(factory: sessionmaker[Session]) -> None:
    c = _client(factory, make_settings(rate_limit_per_minute=2))
    codes = [c.get("/api/v1/albums").status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert c.get("/api/v1/health").status_code == 200  # health is not rate limited


# -- monthly ranking ---------------------------------------------------------------------------
def test_monthly_ranking_without_run_explains_availability(client: TestClient) -> None:
    res = client.get(
        "/api/v1/rankings/monthly", params={"month": "2026-12", "include_partial": True}
    )
    assert res.status_code == 200
    body = res.json()
    assert (
        body["ranking_identity"] == "Digital Popularity / Engagement Ranking (Not Physical Sales)"
    )
    assert body["ranking_run"] is None
    assert body["main_ranking"]["items"] == [] and body["partial_ranking"]["items"] == []
    av = body["availability"]
    assert av["youtube_integration"] == "DISABLED_PENDING_COMPLIANCE"
    assert av["ranking_engine"] == "BLOCKED_PENDING_DECISIONS"
    assert len(av["pending_decisions"]) == 3
    assert body["methodology"]["weights"] == {"spotify": 0.5, "youtube": 0.5}
    ready = av["data_readiness"]
    assert ready["albums_total"] == 0 and ready["ranking_runs_total"] == 0
    assert ready["latest_available_period"] is None and ready["scheduler_job_enabled"] is False
    assert ready["blocking_reasons"] == [
        "RANKING_DECISIONS_PENDING",
        "SCHEDULER_JOB_DISABLED",
        "NO_VALID_SPOTIFY_METRICS",
        "YOUTUBE_PENDING_COMPLIANCE",
        "NO_COMPLETE_DATA",
        "NOT_CALCULATED",
    ]


def test_monthly_ranking_readiness_counts_real_rows(
    client: TestClient, session: Session, catalog: dict[str, Any]
) -> None:
    _store_run(session, catalog["albums"])  # 2026-11
    ready = client.get("/api/v1/rankings/monthly").json()["availability"]["data_readiness"]
    assert ready["albums_total"] == 4
    # a1 and a2 have VALID popularity this month; b1's snapshot has no popularity -> not counted
    assert ready["albums_with_valid_spotify"] == 2
    assert ready["albums_with_youtube_metrics"] == 0
    assert (ready["albums_with_both_sources"], ready["albums_with_one_source"]) == (0, 2)
    assert ready["albums_with_primary_video"] == 1
    assert ready["ranking_runs_total"] == 1 and ready["latest_available_period"] == "2026-11"
    assert "NO_VALID_SPOTIFY_METRICS" not in ready["blocking_reasons"]
    assert "NOT_CALCULATED" in ready["blocking_reasons"]  # current month has no run
    stored = client.get("/api/v1/rankings/monthly", params={"month": "2026-11"}).json()
    assert "NOT_CALCULATED" not in stored["availability"]["data_readiness"]["blocking_reasons"]


def _store_run(session: Session, albums: dict[str, Album]) -> RankingRun:
    run = RankingRun(
        period_month="2026-11",
        ranking_status="finalized",
        ranking_definition="engagement_based",
        weights_used={"spotify": 0.5, "youtube": 0.5},
        normalization_method="percentile_rank",
        missing_data_policy="complete_data_default",
        config_version="test",
        total_albums_evaluated=3,
        is_latest=True,
    )
    session.add(run)
    session.flush()
    session.add_all(
        [
            MonthlyRanking(
                ranking_run_id=run.id,
                album_id=albums["a1"].id,
                composite_score=Decimal("75"),
                rank_position=1,
                score_type="COMPLETE",
                spotify_percentile=Decimal("50"),
                youtube_percentile=Decimal("100"),
                effective_weights={"spotify": 0.5, "youtube": 0.5},
            ),
            MonthlyRanking(
                ranking_run_id=run.id,
                album_id=albums["a2"].id,
                composite_score=Decimal("50"),
                rank_position=2,
                score_type="COMPLETE",
                spotify_percentile=Decimal("100"),
                youtube_percentile=Decimal("0"),
                effective_weights={"spotify": 0.5, "youtube": 0.5},
            ),
            MonthlyRanking(
                ranking_run_id=run.id,
                album_id=albums["b1"].id,
                composite_score=Decimal("100"),
                rank_position=1,
                score_type="PARTIAL_SCORE",
                spotify_percentile=Decimal("100"),
                effective_weights={"spotify": 1.0, "youtube": 0.0},
            ),
        ]
    )
    session.commit()
    return run


def test_monthly_ranking_separates_main_and_partial(
    client: TestClient, session: Session, catalog: dict[str, Any]
) -> None:
    _store_run(session, catalog["albums"])
    body = client.get("/api/v1/rankings/monthly", params={"month": "2026-11"}).json()
    assert body["ranking_run"]["ranking_status"] == "finalized"
    assert body["partial_ranking"] is None  # include_partial defaults to false
    main = body["main_ranking"]["items"]
    assert [(i["rank_position"], i["album"]["title"], i["score_type"]) for i in main] == [
        (1, "First Light", "COMPLETE"),
        (2, "Second_Wave 100%", "COMPLETE"),
    ]
    assert main[0]["available_sources"] == ["spotify", "youtube"]

    body = client.get(
        "/api/v1/rankings/monthly", params={"month": "2026-11", "include_partial": True}
    ).json()
    partial = body["partial_ranking"]["items"]
    assert [(i["album"]["title"], i["score_type"], i["youtube_percentile"]) for i in partial] == [
        ("Solo Debut", "PARTIAL_SCORE", None)
    ]
    assert partial[0]["available_sources"] == ["spotify"]
    assert body["main_ranking"]["total_items"] == 2


def test_monthly_ranking_status_filter_and_validation(
    client: TestClient, session: Session, catalog: dict[str, Any]
) -> None:
    _store_run(session, catalog["albums"])
    assert (
        client.get("/api/v1/rankings/monthly", params={"month": "2026-11", "status": "mtd"}).json()[
            "ranking_run"
        ]
        is None
    )
    assert client.get("/api/v1/rankings/monthly", params={"month": "2026-1"}).status_code == 422
    assert client.get("/api/v1/rankings/monthly", params={"status": "weekly"}).status_code == 422
