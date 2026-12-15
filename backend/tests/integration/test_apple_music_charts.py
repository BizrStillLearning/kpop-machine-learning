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
