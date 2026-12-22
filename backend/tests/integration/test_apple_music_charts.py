"""Apple Music chart ingestion against the test DB (mocked HTTP, SYNTHETIC chart data)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Album, ChartEntry, IngestionRun
from app.ingestion.apple_music_charts import AppleMusicChartIngestion
from app.integrations.apple_music import AppleMusicClient
from tests.helpers import Recorder, make_album, make_artist, no_sleep
from tests.unit.test_apple_music import album, chart_page, settings_for

pytestmark = pytest.mark.db
DAY1 = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
DAY2 = datetime(2026, 12, 16, 9, 0, tzinfo=UTC)


def _ingest(
    factory: sessionmaker[Session],
    path: Path,
    charts: dict[str, Any],
    now: datetime = DAY1,
) -> Any:
    def route(request: httpx.Request) -> httpx.Response:
        storefront = request.url.path.split("/")[3]
        body = charts[storefront]
        if callable(body):
            return body(request)
        return body if isinstance(body, httpx.Response) else httpx.Response(200, json=body)

    client = AppleMusicClient(
        settings_for(path, http_max_retries=0), http_client=Recorder(route).client(), sleep=no_sleep
    )
    return AppleMusicChartIngestion(client, factory, list(charts), limit=200, now=lambda: now).run()


def test_charts_are_stored_per_storefront_and_linked_only_by_upc(
    factory: sessionmaker[Session], session: Session, key_pair: tuple[Path, Any]
) -> None:
    artist = make_artist(session, "Test Group")
    upc_album = make_album(session, artist, "Same UPC", barcode="8800000000017")
    same_title = make_album(session, artist, "Chart Album 2")  # title match must NOT link
    session.commit()

    result = _ingest(
        factory,
        key_pair[0],
        {
            "kr": chart_page([album(1, upc="08800000000017"), album(2)]),  # leading 0: same code
            "id": chart_page([album(3)]),
        },
    )
    assert (result.status, result.entries, result.linked_albums) == ("succeeded", 3, 1)
    assert result.storefronts == {"kr": 2, "id": 1}

    rows = (
        session.execute(select(ChartEntry).order_by(ChartEntry.storefront, ChartEntry.position))
        .scalars()
        .all()
    )
    assert [(r.storefront, r.position, r.title, r.chart) for r in rows] == [
        ("id", 1, "Chart Album 3", "most-played"),
        ("kr", 1, "Chart Album 1", "most-played"),
        ("kr", 2, "Chart Album 2", "most-played"),
    ]
    kr1 = rows[1]
    assert kr1.album_id == upc_album.id and kr1.snapshot_date == date(2026, 12, 15)
    assert kr1.artwork_url == "https://example.invalid/600x600bb.jpg"
    assert rows[2].album_id is None  # same title, no UPC: never linked
    session.expire_all()
    assert session.get(Album, upc_album.id).apple_music_album_id == "1001"  # type: ignore[union-attr]
    assert session.get(Album, same_title.id).apple_music_album_id is None  # type: ignore[union-attr]
    # album metadata is never rewritten from chart data
    assert session.get(Album, upc_album.id).title == "Same UPC"  # type: ignore[union-attr]
    run = session.get(IngestionRun, rows[0].ingestion_run_id)
    assert run is not None and run.source_name == "apple_music"


def test_rerun_same_day_replaces_and_next_day_keeps_history(
    factory: sessionmaker[Session], session: Session, key_pair: tuple[Path, Any]
) -> None:
    _ingest(factory, key_pair[0], {"kr": chart_page([album(1), album(2)])})
    _ingest(factory, key_pair[0], {"kr": chart_page([album(2), album(1)])})  # same day, new order
    count = select(func.count()).select_from(ChartEntry)
    assert session.execute(count).scalar_one() == 2
    top = session.execute(select(ChartEntry.title).where(ChartEntry.position == 1)).scalar_one()
    assert top == "Chart Album 2"

    _ingest(factory, key_pair[0], {"kr": chart_page([album(1)])}, now=DAY2)
    by_day = dict(
        session.execute(
            select(ChartEntry.snapshot_date, func.count()).group_by(ChartEntry.snapshot_date)
        ).all()
    )
    assert by_day == {date(2026, 12, 15): 2, date(2026, 12, 16): 1}


def test_one_failing_storefront_does_not_stop_the_other(
    factory: sessionmaker[Session], session: Session, key_pair: tuple[Path, Any]
) -> None:
    result = _ingest(
        factory,
        key_pair[0],
        {"kr": httpx.Response(500, json={"errors": []}), "id": chart_page([album(1)])},
    )
    assert result.status == "partial" and result.failed_storefronts == ["kr"]
    assert result.storefronts == {"id": 1}
    stored = session.execute(select(ChartEntry.storefront).distinct()).scalars().all()
    assert stored == ["id"]
    run = session.execute(select(IngestionRun).where(IngestionRun.source_name == "apple_music"))
    assert "kr:" in (run.scalar_one().error_summary or "")


def test_all_storefronts_failing_marks_run_failed_and_stores_nothing(
    factory: sessionmaker[Session], session: Session, key_pair: tuple[Path, Any]
) -> None:
    result = _ingest(factory, key_pair[0], {"kr": httpx.Response(503), "id": httpx.Response(401)})
    assert result.status == "failed" and result.entries == 0
    assert session.execute(select(func.count()).select_from(ChartEntry)).scalar_one() == 0


def _titles(session: Session, storefront: str) -> list[str]:
    stmt = select(ChartEntry.title).where(ChartEntry.storefront == storefront)
    return list(session.execute(stmt.order_by(ChartEntry.position)).scalars())


def _last_run(session: Session) -> IngestionRun:
    stmt = select(IngestionRun).order_by(IngestionRun.started_at.desc()).limit(1)
    return session.execute(stmt).scalar_one()


@pytest.mark.parametrize(
    "empty",
    [
        chart_page([]),
        {"results": {}},
        chart_page([{"id": "1", "type": "albums"}]),  # nothing storable: no attributes
    ],
    ids=["no-data", "no-chart", "no-attributes"],
)
def test_empty_chart_keeps_the_snapshot_and_is_a_failure(
    factory: sessionmaker[Session],
    session: Session,
    key_pair: tuple[Path, Any],
    empty: dict[str, Any],
) -> None:
    _ingest(factory, key_pair[0], {"kr": chart_page([album(1), album(2)])})

    result = _ingest(factory, key_pair[0], {"kr": empty, "id": chart_page([album(3)])})
    assert result.status == "partial" and result.failed_storefronts == ["kr"]
    assert result.storefronts == {"id": 1} and result.entries == 1
    assert _titles(session, "kr") == ["Chart Album 1", "Chart Album 2"]
    assert "kr: " in (_last_run(session).error_summary or "")

    result = _ingest(factory, key_pair[0], {"kr": empty})  # only storefront: the run failed
    assert result.status == "failed" and result.entries == 0
    assert len(_titles(session, "kr")) == 2


def _endless(request: httpx.Request) -> httpx.Response:
    """Every page links to another: more pages than max_pages (5)."""
    n = int(request.url.params.get("offset", "0"))
    return httpx.Response(
        200, json=chart_page([album(n + 10)], f"/v1/catalog/kr/charts?offset={n + 1}")
    )


def _second_page_missing(request: httpx.Request) -> httpx.Response:
    if request.url.params.get("offset"):
        return httpx.Response(200, json={"results": {"albums": []}})
    return httpx.Response(200, json=chart_page([album(10)], "/v1/catalog/kr/charts?offset=1"))


@pytest.mark.parametrize(
    ("incomplete", "reason"),
    [
        (_endless, "APPLE_MUSIC_MAX_PAGES"),
        (_second_page_missing, "page 2"),
        (
            httpx.Response(403, json={"errors": [{"status": "403", "code": "40300"}]}),
            "HTTP 403 (Apple error code 40300)",
        ),
    ],
    ids=["next-at-max-pages", "followed-page-missing", "apple-error-code"],
)
def test_incomplete_chart_keeps_the_snapshot_and_records_why(
    factory: sessionmaker[Session],
    session: Session,
    key_pair: tuple[Path, Any],
    incomplete: Any,
    reason: str,
) -> None:
    _ingest(factory, key_pair[0], {"kr": chart_page([album(1), album(2)])})

    result = _ingest(factory, key_pair[0], {"kr": incomplete, "id": chart_page([album(3)])})
    assert result.status == "partial" and result.failed_storefronts == ["kr"]
    assert _titles(session, "kr") == ["Chart Album 1", "Chart Album 2"]
    summary = _last_run(session).error_summary or ""
    assert "kr: " in summary and reason in summary
    assert "Bearer" not in summary and "PRIVATE KEY" not in summary


def test_database_error_is_isolated_and_rolls_back_only_its_storefront(
    factory: sessionmaker[Session], session: Session, key_pair: tuple[Path, Any]
) -> None:
    _ingest(factory, key_pair[0], {"kr": chart_page([album(1), album(2)])})

    too_long = album(3) | {"id": "9" * 40}  # chart_entries.external_album_id is VARCHAR(32)
    result = _ingest(
        factory, key_pair[0], {"kr": chart_page([too_long]), "id": chart_page([album(4)])}
    )
    assert result.status == "partial" and result.failed_storefronts == ["kr"]
    assert _titles(session, "kr") == ["Chart Album 1", "Chart Album 2"]  # DELETE rolled back
    assert _titles(session, "id") == ["Chart Album 4"]
    run = _last_run(session)
    assert run.status == "partial" and run.finished_at is not None


def test_unexpected_error_finishes_the_run_as_failed_and_is_raised(
    factory: sessionmaker[Session],
    session: Session,
    key_pair: tuple[Path, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom(*_: Any, **__: Any) -> Any:
        raise RuntimeError("boom")

    monkeypatch.setattr(AppleMusicClient, "album_chart", boom)
    with pytest.raises(RuntimeError):
        _ingest(factory, key_pair[0], {"kr": chart_page([album(1)])})
    run = _last_run(session)
    assert run.status == "failed" and run.finished_at is not None
    assert "RuntimeError: boom" in (run.error_summary or "")
