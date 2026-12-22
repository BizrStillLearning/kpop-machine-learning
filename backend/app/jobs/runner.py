"""Scheduled job registry and runner (provider-agnostic: GitHub Actions or PaaS Cron call the CLI).

Guarantees:
- a job runs only if listed in SCHEDULER_ENABLED_JOBS;
- jobs that depend on YouTube compliance are BLOCKED unless YOUTUBE_COMPLIANCE_APPROVED=true;
- overlapping runs are prevented with a PostgreSQL advisory lock;
- every run ends with a logged outcome (succeeded / failed / skipped / blocked);
- jobs are idempotent (upserts keyed by snapshot date; ranking runs supersede `is_latest`).
"""

from __future__ import annotations

import logging
import zlib
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.errors import AppError
from app.db.enums import IngestionStatus
from app.ingestion.retention import apply_youtube_retention

logger = logging.getLogger(__name__)


class JobStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"
    BLOCKED = "blocked"


@dataclass
class JobOutcome:
    job: str
    status: JobStatus
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass
class JobContext:
    settings: Settings
    factory: sessionmaker[Session]
    dry_run: bool
    now: datetime
    clients: dict[str, Any] = field(default_factory=dict)  # injectable for tests


@dataclass(frozen=True)
class JobSpec:
    name: str
    description: str
    handler: Callable[[JobContext], dict[str, Any]]
    requires_youtube_compliance: bool = False
    blocked_reason: str | None = None  # permanently blocked until implemented/approved


def read_watchlist(path: str) -> list[str]:
    file = Path(path)
    if not file.exists():
        return []
    lines = (line.strip() for line in file.read_text(encoding="utf-8").splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def catalog_group_mbids(factory: sessionmaker[Session]) -> list[str]:
    from sqlalchemy import select

    from app.db.models import Artist

    with factory() as session:
        rows = session.execute(
            select(Artist.musicbrainz_id)
            .where(Artist.catalog_synced_at.is_not(None), Artist.musicbrainz_id.is_not(None))
            .order_by(Artist.name)
        ).scalars()
        return [mbid for mbid in rows if mbid]


def _catalog_sync(ctx: JobContext) -> dict[str, Any]:
    from app.ingestion.catalog_pipeline import CatalogImport, default_catalog_queries
    from app.integrations.musicbrainz import MusicBrainzClient

    if ctx.dry_run:
        return {"would_search": default_catalog_queries(ctx.now.date())}
    client = ctx.clients.get("musicbrainz") or MusicBrainzClient(ctx.settings)
    result = CatalogImport(client, ctx.factory, now=lambda: ctx.now).run()
    return _ingestion_detail(result) | {"discovered": result.discovered}


def _album_catalog_sync(ctx: JobContext) -> dict[str, Any]:
    from app.ingestion.album_catalog import AlbumCatalogIngestion
    from app.integrations.musicbrainz import MusicBrainzClient

    if ctx.dry_run:
        return {"would_sync_groups": len(catalog_group_mbids(ctx.factory))}
    client = ctx.clients.get("musicbrainz") or MusicBrainzClient(ctx.settings)
    result = AlbumCatalogIngestion(client, ctx.factory, ctx.settings.release_types).run()
    return _ingestion_detail(result) | {"albums": result.albums, "groups": result.groups}


def _spotify_catalog_sync(ctx: JobContext) -> dict[str, Any]:
    from app.ingestion.spotify_catalog import SpotifyCatalogSync
    from app.integrations.spotify import SpotifyClient

    if ctx.dry_run:
        return {"note": "dry run: no Spotify requests sent"}
    client = ctx.clients.get("spotify") or SpotifyClient(ctx.settings)
    return _ingestion_detail(SpotifyCatalogSync(client, ctx.factory).run())


def _musicbrainz_sync(ctx: JobContext) -> dict[str, Any]:
    from app.ingestion.musicbrainz_pipeline import MusicBrainzIngestion
    from app.integrations.musicbrainz import MusicBrainzClient

    mbids = read_watchlist(ctx.settings.watchlist_path)
    if not mbids:
        return {
            "note": f"watchlist empty or missing: {ctx.settings.watchlist_path}",
            "processed": 0,
        }
    if ctx.dry_run:
        return {"would_ingest_artists": len(mbids)}
    client = ctx.clients.get("musicbrainz") or MusicBrainzClient(ctx.settings)
    result = MusicBrainzIngestion(client, ctx.factory, ctx.settings.release_types).run(mbids)
    return _ingestion_detail(result)


def _spotify_snapshot(ctx: JobContext) -> dict[str, Any]:
    from app.ingestion.spotify_pipeline import SpotifySnapshotIngestion
    from app.integrations.spotify import SpotifyClient

    if ctx.dry_run:
        return {"note": "dry run: no Spotify requests sent"}
    client = ctx.clients.get("spotify") or SpotifyClient(ctx.settings)
    return _ingestion_detail(SpotifySnapshotIngestion(client, ctx.factory).run())


def _apple_music_charts(ctx: JobContext) -> dict[str, Any]:
    from app.ingestion.apple_music_charts import AppleMusicChartIngestion
    from app.integrations.apple_music import AppleMusicClient

    if ctx.dry_run:
        return {"note": "dry run: no Apple Music requests sent"}
    s = ctx.settings
    client = ctx.clients.get("apple_music") or AppleMusicClient(s)
    result = AppleMusicChartIngestion(
        client,
        ctx.factory,
        s.apple_music_storefront_list,
        limit=s.apple_music_chart_limit,
        max_pages=s.apple_music_max_pages,
    ).run()
    if result.status != "succeeded":  # partial too: stored storefronts stay, the job is flagged
        raise JobFailed(result.__dict__)
    return result.__dict__


def _ingestion_detail(result: Any) -> dict[str, Any]:
    detail = {
        "run_id": result.run_id,
        "ingestion_status": result.status.value,
        "processed": result.processed,
        "failed": result.failed,
    }
    if result.status == IngestionStatus.FAILED:
        raise JobFailed(detail)
    return detail


def _youtube_retention(ctx: JobContext) -> dict[str, Any]:
    with ctx.factory() as session, session.begin():
        result = apply_youtube_retention(session, ctx.now, dry_run=ctx.dry_run)
    return {
        "marked_stale": result.marked_stale,
        "deleted_expired": result.deleted_expired,
        "dry_run": result.dry_run,
    }


def _monthly_ranking(ctx: JobContext) -> dict[str, Any]:
    from app.services.ranking import calculate_and_store, current_period_month, ranking_config

    ranking_config(ctx.settings)  # raises RankingBlockedError when decisions are PENDING
    period = current_period_month(ctx.now)
    if ctx.dry_run:
        return {"period_month": period, "note": "dry run: nothing stored"}
    with ctx.factory() as session, session.begin():
        run, result = calculate_and_store(session, ctx.settings, period, ctx.now)
        return {
            "period_month": period,
            "ranking_run_id": str(run.id),
            "ranking_status": run.ranking_status,
            "main": len(result.main),
            "partial": len(result.partial),
            "suppressed_groups": result.suppressed_groups,
        }


#: Spotify Developer Terms IV.3.1.1 forbid persistent copies/databases of Spotify Content. Jobs
#: that store Spotify API data stay blocked until the owner has reviewed the terms.
SPOTIFY_STORAGE_BLOCKED = (
    "PENDING: storing Spotify API data needs the owner's review of Spotify Developer Terms "
    "IV.3.1.1 (no persistent copies or databases of Spotify Content); see "
    "docs/SPOTIFY_FEASIBILITY_REPORT.md"
)


class JobFailed(Exception):
    def __init__(self, detail: dict[str, Any]) -> None:
        super().__init__("job failed")
        self.detail = detail


JOBS: dict[str, JobSpec] = {
    spec.name: spec
    for spec in (
        JobSpec(
            "musicbrainz_sync", "Refresh catalog metadata for watchlist artists", _musicbrainz_sync
        ),
        JobSpec(
            "catalog_sync", "Import/refresh K-pop groups + members (MusicBrainz)", _catalog_sync
        ),
        JobSpec(
            "album_catalog_sync",
            "Albums + Cover Art Archive covers for catalog groups (MusicBrainz)",
            _album_catalog_sync,
        ),
        JobSpec(
            "spotify_catalog_sync",
            "Link catalog artists/albums to Spotify (by IDs and UPC only)",
            _spotify_catalog_sync,
            blocked_reason=SPOTIFY_STORAGE_BLOCKED,
        ),
        JobSpec(
            "spotify_snapshot",
            "Daily Spotify snapshot for linked albums",
            _spotify_snapshot,
            blocked_reason=SPOTIFY_STORAGE_BLOCKED,
        ),
        JobSpec(
            "apple_music_charts",
            "Daily Apple Music album chart snapshot (storefronts from APPLE_MUSIC_STOREFRONTS)",
            _apple_music_charts,
        ),
        JobSpec("monthly_ranking", "Calculate month-to-date engagement ranking", _monthly_ranking),
        JobSpec(
            "youtube_snapshot",
            "Daily YouTube statistics snapshot",
            lambda ctx: {},
            requires_youtube_compliance=True,
            blocked_reason="not implemented: storage of YouTube API Data is PENDING compliance",
        ),
        JobSpec(
            "youtube_retention",
            "Mark stale / delete expired YouTube raw statistics",
            _youtube_retention,
            requires_youtube_compliance=True,
        ),
    )
}


def _lock_key(name: str) -> int:
    return zlib.crc32(f"kpop-job:{name}".encode())


def run_job(
    name: str,
    settings: Settings,
    factory: sessionmaker[Session],
    *,
    dry_run: bool = False,
    now: datetime | None = None,
    clients: dict[str, Any] | None = None,
) -> JobOutcome:
    spec = JOBS.get(name)
    if spec is None:
        return _done(JobOutcome(name, JobStatus.FAILED, {"error": "unknown job"}))
    if spec.blocked_reason:
        return _done(JobOutcome(name, JobStatus.BLOCKED, {"reason": spec.blocked_reason}))
    if spec.requires_youtube_compliance and not settings.youtube_compliance_approved:
        return _done(
            JobOutcome(name, JobStatus.BLOCKED, {"reason": "YouTube compliance review PENDING"})
        )
    if name not in settings.enabled_jobs:
        return _done(
            JobOutcome(name, JobStatus.SKIPPED, {"reason": "not listed in SCHEDULER_ENABLED_JOBS"})
        )

    ctx = JobContext(settings, factory, dry_run, now or datetime.now(UTC), clients or {})
    with factory() as lock_session:
        acquired = lock_session.execute(
            text("SELECT pg_try_advisory_lock(:k)"), {"k": _lock_key(name)}
        ).scalar_one()
        if not acquired:
            return _done(JobOutcome(name, JobStatus.SKIPPED, {"reason": "already running"}))
        try:
            logger.info("job started", extra={"job": name, "dry_run": dry_run})
            detail = spec.handler(ctx)
            outcome = JobOutcome(name, JobStatus.SUCCEEDED, detail)
        except JobFailed as exc:
            outcome = JobOutcome(name, JobStatus.FAILED, exc.detail)
        except AppError as exc:
            status = JobStatus.BLOCKED if exc.code == "RANKING_BLOCKED" else JobStatus.FAILED
            outcome = JobOutcome(name, status, {"error": exc.message, "details": exc.details})
        except Exception as exc:
            logger.exception("job crashed", extra={"job": name})
            outcome = JobOutcome(name, JobStatus.FAILED, {"error": type(exc).__name__})
        finally:
            lock_session.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": _lock_key(name)})
            lock_session.commit()
    return _done(outcome)


def _done(outcome: JobOutcome) -> JobOutcome:
    level = (
        logging.INFO
        if outcome.status in (JobStatus.SUCCEEDED, JobStatus.SKIPPED)
        else logging.WARNING
    )
    logger.log(
        level,
        "job finished",
        extra={"job": outcome.job, "status": outcome.status.value, **{"detail": outcome.detail}},
    )
    return outcome
