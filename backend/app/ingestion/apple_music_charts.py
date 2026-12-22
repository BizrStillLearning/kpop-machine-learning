"""Apple Music album charts -> `chart_entries` (one ingestion run per call).

- Each storefront is fetched and stored in its own transaction: a failing storefront is recorded
  as an error and does not stop the others (run status `partial`).
- Idempotent per day: the rows of (platform, storefront, chart_type, chart, snapshot_date) are
  replaced as a whole; earlier days stay as history. A chart with nothing to store is an error
  and never replaces a stored snapshot.
- Albums are linked only by exact UPC match with `albums.barcode` (MusicBrainz). Titles are never
  used to match, and album metadata is never changed from chart data.
- A chart position is a popularity order, not a stream count.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError, ConfigurationError, ExternalAPIError
from app.db.enums import IngestionSource
from app.db.models import Album, ChartEntry
from app.ingestion import normalize as nz
from app.ingestion.runs import IngestionRunTracker
from app.integrations.apple_music import DEFAULT_CHART, AppleMusicClient, ChartAlbum

logger = logging.getLogger(__name__)
PLATFORM = "apple_music"
CHART_TYPE = "albums"
ARTWORK_SIZE = 600


@dataclass
class AppleMusicChartResult:
    run_id: str
    status: str
    snapshot_date: str
    entries: int = 0
    linked_albums: int = 0
    storefronts: dict[str, int] = field(default_factory=dict)
    failed_storefronts: list[str] = field(default_factory=list)


def artwork_url(template: str | None) -> str | None:
    if not template:
        return None
    return template.replace("{w}", str(ARTWORK_SIZE)).replace("{h}", str(ARTWORK_SIZE))


def _album_by_upc(session: Session, upc: str | None) -> Album | None:
    """Exact UPC/EAN match only; ambiguous matches (several albums) link nothing."""
    if not upc:
        return None
    stripped = upc.lstrip("0")
    candidates = session.execute(
        select(Album).where(Album.barcode.is_not(None), Album.barcode.like(f"%{stripped}"))
    ).scalars()
    matches = [a for a in candidates if nz.same_barcode(a.barcode, upc)]
    return matches[0] if len(matches) == 1 else None


def store_chart(
    session: Session,
    run_id: uuid.UUID,
    storefront: str,
    items: list[ChartAlbum],
    snapshot: date,
    fetched_at: datetime,
    chart: str = DEFAULT_CHART,
) -> tuple[int, int]:
    """Replace one storefront's chart for `snapshot`. Returns (stored entries, linked albums)."""
    if not any(item.album.attributes for item in items):
        raise ExternalAPIError("apple_music: chart has no albums to store", source=PLATFORM)
    session.execute(
        delete(ChartEntry).where(
            ChartEntry.platform == PLATFORM,
            ChartEntry.storefront == storefront,
            ChartEntry.chart_type == CHART_TYPE,
            ChartEntry.chart == chart,
            ChartEntry.snapshot_date == snapshot,
        )
    )
    stored = linked = 0
    for item in items:
        attrs = item.album.attributes
        if attrs is None:  # no title/artist: not stored rather than invented
            continue
        stored += 1
        upc = nz.normalize_barcode(attrs.upc)
        album = _album_by_upc(session, upc)
        if album is not None:
            if album.apple_music_album_id is None:
                taken = session.execute(
                    select(Album.id).where(Album.apple_music_album_id == item.album.id)
                ).scalar_one_or_none()
                if taken is None:
                    album.apple_music_album_id = item.album.id
            linked += 1
        session.add(
            ChartEntry(
                ingestion_run_id=run_id,
                platform=PLATFORM,
                storefront=storefront,
                chart_type=CHART_TYPE,
                chart=item.chart,
                chart_name=(item.chart_name or None) and item.chart_name[:255],
                snapshot_date=snapshot,
                position=item.position,
                external_album_id=item.album.id,
                title=attrs.name[:500],
                artist_name=attrs.artist_name[:500],
                release_date=nz.parse_full_date(attrs.release_date),
                artwork_url=artwork_url(attrs.artwork.url if attrs.artwork else None),
                upc=upc,
                album_id=album.id if album else None,
                fetched_at=fetched_at,
            )
        )
    session.flush()
    return stored, linked


class AppleMusicChartIngestion:
    def __init__(
        self,
        client: AppleMusicClient,
        factory: sessionmaker[Session],
        storefronts: list[str],
        *,
        limit: int = 200,
        max_pages: int = 5,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._client = client
        self._factory = factory
        self._storefronts = storefronts
        self._limit = limit
        self._max_pages = max_pages
        self._now = now

    def run(self) -> AppleMusicChartResult:
        if not self._storefronts:  # a run that fetches nothing must not report success
            raise ConfigurationError("APPLE_MUSIC_STOREFRONTS is empty: no storefront to fetch")
        tracker = IngestionRunTracker(self._factory, IngestionSource.APPLE_MUSIC)
        run_id = tracker.start()
        now = self._now()
        result = AppleMusicChartResult(str(run_id), "", now.date().isoformat())
        per_storefront: dict[str, dict[str, int]] = {}
        try:
            for storefront in self._storefronts:
                try:
                    items = self._client.album_chart(
                        storefront, limit=self._limit, max_pages=self._max_pages
                    )
                    with self._factory() as session, session.begin():
                        entries, linked = store_chart(
                            session, run_id, storefront, items, now.date(), now
                        )
                except (AppError, ValueError, SQLAlchemyError) as exc:
                    # one storefront failing must not stop the others
                    tracker.stats.record_error(f"{storefront}: {exc}")
                    result.failed_storefronts.append(storefront)
                    continue
                tracker.stats.processed += entries
                result.entries += entries
                result.linked_albums += linked
                result.storefronts[storefront] = entries
                per_storefront[storefront] = {"entries": entries, "linked": linked}
        except Exception as exc:
            tracker.finish(fatal_error=f"{type(exc).__name__}: {exc}")
            raise
        result.status = tracker.finish().value
        logger.info(
            "apple music charts finished",
            extra={
                "run_id": result.run_id,
                "status": result.status,
                "snapshot_date": result.snapshot_date,
                "storefronts": per_storefront,
                "failed_storefronts": result.failed_storefronts,
            },
        )
        return result
