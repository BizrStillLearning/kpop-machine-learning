"""Monthly ranking service: signal loading, persistence and reads (ranking tables)."""

from __future__ import annotations

import calendar
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.db.enums import AvailabilityStatus, DataStatus, IngestionSource, Platform, RankingStatus
from app.db.models import Album, AlbumVideo, MonthlyRanking, RankingRun
from app.db.models import ExternalPlatformMetric as M
from app.ingestion.runs import last_successful_ingestion
from app.schemas.api import RankingDataReadiness
from app.services.ranking_engine import AlbumSignals, RankingComputation, compute_ranking

RANKING_DEFINITION = "engagement_based"
NORMALIZATION_METHOD = "percentile_rank"
MISSING_DATA_POLICY = "complete_data_default"
WEIGHTS_USED = {"spotify": 0.5, "youtube": 0.5}
ENGINE_VERSION = "s2v1"


class RankingBlockedError(AppError):
    code = "RANKING_BLOCKED"
    status_code = 409


@dataclass(frozen=True)
class RankingConfig:
    tie_method: str
    min_cohort_size: int
    spotify_signal: str
    youtube_enabled: bool

    @property
    def version(self) -> str:
        # Fits VARCHAR(50): e.g. "s2v1|tie=average|min=10|sp=period_average|yt=off".
        return (
            f"{ENGINE_VERSION}|tie={self.tie_method}|min={self.min_cohort_size}"
            f"|sp={self.spotify_signal}|yt={'on' if self.youtube_enabled else 'off'}"
        )


def pending_decisions(settings: Settings) -> list[str]:
    missing = []
    if not settings.ranking_tie_method:
        missing.append("RANKING_TIE_METHOD (tie handling)")
    if settings.ranking_min_cohort_size is None:
        missing.append("RANKING_MIN_COHORT_SIZE (minimum cohort size)")
    if not settings.ranking_spotify_signal:
        missing.append("RANKING_SPOTIFY_SIGNAL (final Spotify scoring methodology)")
    return missing


def ranking_config(settings: Settings) -> RankingConfig:
    missing = pending_decisions(settings)
    if missing:
        raise RankingBlockedError(
            "Ranking calculation is blocked: PENDING decisions not configured",
            details={"pending": missing},
        )
    assert settings.ranking_min_cohort_size is not None
    return RankingConfig(
        tie_method=settings.ranking_tie_method,
        min_cohort_size=settings.ranking_min_cohort_size,
        spotify_signal=settings.ranking_spotify_signal,
        youtube_enabled=settings.youtube_compliance_approved,
    )


def month_bounds(period_month: str) -> tuple[date, date]:
    year, month = (int(p) for p in period_month.split("-"))
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def current_period_month(now: datetime | None = None) -> str:
    now = now or datetime.now(UTC)
    return f"{now.year:04d}-{now.month:02d}"


def status_for_period(period_month: str, now: datetime) -> RankingStatus:
    _, last = month_bounds(period_month)
    return RankingStatus.FINALIZED if now.date() > last else RankingStatus.MTD


# -- signal loading ----------------------------------------------------------------------------
def load_spotify_signals(
    session: Session, period_month: str, method: str
) -> dict[uuid.UUID, Decimal]:
    start, end = month_bounds(period_month)
    base = (
        (M.platform == Platform.SPOTIFY.value)
        & (M.data_status == DataStatus.VALID.value)
        & (M.spotify_popularity.is_not(None))
        & (M.snapshot_date.between(start, end))
    )
    if method == "period_average":
        rows = session.execute(
            select(M.album_id, func.avg(M.spotify_popularity)).where(base).group_by(M.album_id)
        ).all()
        return {a: Decimal(v).quantize(Decimal("0.0001")) for a, v in rows}
    if method == "latest":
        rows = session.execute(
            select(M.album_id, M.spotify_popularity)
            .where(base)
            .ext(distinct_on(M.album_id))
            .order_by(M.album_id, M.snapshot_date.desc())
        ).all()
        return {a: Decimal(v) for a, v in rows if v is not None}
    raise ValueError(f"unknown spotify signal {method!r}")


def load_youtube_delta_views(session: Session, period_month: str) -> dict[uuid.UUID, Decimal]:
    """Delta views = latest - earliest snapshot of the album's primary active video within the
    period. Requires two distinct snapshot dates; negative deltas (counter corrections) are
    treated as unavailable. Only called when YouTube compliance has been approved."""
    start, end = month_bounds(period_month)
    rows = session.execute(
        select(M.album_id, M.snapshot_date, M.youtube_view_count)
        .join(AlbumVideo, AlbumVideo.id == M.album_video_id)
        .where(
            (M.platform == Platform.YOUTUBE.value)
            & (M.data_status.in_([DataStatus.VALID.value, DataStatus.STALE.value]))
            & (M.youtube_view_count.is_not(None))
            & (M.snapshot_date.between(start, end))
            & (AlbumVideo.is_primary.is_(True))
            & (AlbumVideo.availability_status == AvailabilityStatus.ACTIVE.value)
        )
        .order_by(M.album_id, M.snapshot_date)
    ).all()
    series: dict[uuid.UUID, list[tuple[date, int]]] = {}
    for album_id, snap, views in rows:
        if views is not None:
            series.setdefault(album_id, []).append((snap, views))
    out: dict[uuid.UUID, Decimal] = {}
    for album_id, points in series.items():
        if len(points) >= 2 and points[-1][0] > points[0][0]:
            delta = points[-1][1] - points[0][1]
            if delta >= 0:
                out[album_id] = Decimal(delta)
    return out


# -- calculation + persistence -----------------------------------------------------------------
def calculate_and_store(
    session: Session, settings: Settings, period_month: str, now: datetime | None = None
) -> tuple[RankingRun, RankingComputation]:
    config = ranking_config(settings)
    now = now or datetime.now(UTC)
    spotify = load_spotify_signals(session, period_month, config.spotify_signal)
    youtube = load_youtube_delta_views(session, period_month) if config.youtube_enabled else {}
    album_ids = sorted(set(spotify) | set(youtube), key=str)
    signals = [AlbumSignals(a, spotify.get(a), youtube.get(a)) for a in album_ids]
    result = compute_ranking(
        signals,
        tie_method=config.tie_method,  # type: ignore[arg-type]
        min_cohort_size=config.min_cohort_size,
    )
    status = status_for_period(period_month, now)

    session.execute(
        update(RankingRun)
        .where(
            RankingRun.period_month == period_month,
            RankingRun.ranking_status == status.value,
            RankingRun.is_latest.is_(True),
        )
        .values(is_latest=False)
    )
    run = RankingRun(
        period_month=period_month,
        ranking_status=status.value,
        ranking_definition=RANKING_DEFINITION,
        weights_used=WEIGHTS_USED,
        normalization_method=NORMALIZATION_METHOD,
        missing_data_policy=MISSING_DATA_POLICY,
        config_version=config.version,
        total_albums_evaluated=result.total_albums_evaluated,
        is_latest=True,
        calculated_at=now,
    )
    session.add(run)
    session.flush()
    for item in [*result.main, *result.partial]:
        session.add(
            MonthlyRanking(
                ranking_run_id=run.id,
                album_id=item.album_id,
                composite_score=item.composite_score,
                rank_position=item.rank_position,
                score_type=item.score_type,
                spotify_percentile=item.spotify_percentile,
                youtube_percentile=item.youtube_percentile,
                effective_weights=item.effective_weights,
            )
        )
    session.flush()
    return run, result


def latest_run(session: Session, period_month: str, status: str | None) -> RankingRun | None:
    stmt = select(RankingRun).where(
        RankingRun.period_month == period_month, RankingRun.is_latest.is_(True)
    )
    if status:
        stmt = stmt.where(RankingRun.ranking_status == status)
    # Prefer a finalized run over month-to-date when no status is requested.
    stmt = stmt.order_by(
        (RankingRun.ranking_status == RankingStatus.FINALIZED.value).desc(),
        RankingRun.calculated_at.desc(),
    ).limit(1)
    return session.execute(stmt).scalar_one_or_none()


def data_readiness(
    session: Session, settings: Settings, period_month: str, run: RankingRun | None
) -> RankingDataReadiness:
    """Real database counts for the period, plus the concrete reasons a ranking is missing."""
    start, end = month_bounds(period_month)
    in_period = M.snapshot_date.between(start, end)
    spotify_ids = set(
        session.execute(
            select(M.album_id)
            .distinct()
            .where(
                in_period,
                M.platform == Platform.SPOTIFY.value,
                M.data_status == DataStatus.VALID.value,
                M.spotify_popularity.is_not(None),
            )
        ).scalars()
    )
    youtube_ids = set(
        session.execute(
            select(M.album_id)
            .distinct()
            .where(
                in_period,
                M.platform == Platform.YOUTUBE.value,
                M.youtube_view_count.is_not(None),
            )
        ).scalars()
    )

    def count(stmt):  # type: ignore[no-untyped-def]
        return session.execute(stmt).scalar_one()

    latest = session.execute(
        select(func.max(RankingRun.period_month)).where(RankingRun.is_latest.is_(True))
    ).scalar_one()
    readiness = RankingDataReadiness(
        albums_total=count(select(func.count()).select_from(Album)),
        albums_spotify_linked=count(
            select(func.count()).select_from(Album).where(Album.spotify_album_id.is_not(None))
        ),
        albums_with_valid_spotify=len(spotify_ids),
        albums_with_youtube_metrics=len(youtube_ids),
        albums_with_both_sources=len(spotify_ids & youtube_ids),
        albums_with_one_source=len(spotify_ids ^ youtube_ids),
        albums_with_primary_video=count(
            select(func.count(func.distinct(AlbumVideo.album_id))).where(
                AlbumVideo.is_primary.is_(True),
                AlbumVideo.availability_status == AvailabilityStatus.ACTIVE.value,
            )
        ),
        ranking_runs_total=count(select(func.count()).select_from(RankingRun)),
        latest_available_period=latest,
        spotify_configured=settings.spotify_configured,
        last_spotify_snapshot_at=last_successful_ingestion(session).get(
            IngestionSource.SPOTIFY.value
        ),
        scheduler_job_enabled="monthly_ranking" in settings.enabled_jobs,
        blocking_reasons=[],
    )
    reasons = readiness.blocking_reasons
    if pending_decisions(settings):
        reasons.append("RANKING_DECISIONS_PENDING")
    if not readiness.scheduler_job_enabled:
        reasons.append("SCHEDULER_JOB_DISABLED")
    if not readiness.spotify_configured:
        reasons.append("SPOTIFY_NOT_CONFIGURED")
    if not spotify_ids:
        reasons.append("NO_VALID_SPOTIFY_METRICS")
    if not settings.youtube_compliance_approved:
        reasons.append("YOUTUBE_PENDING_COMPLIANCE")
    if not readiness.albums_with_both_sources:
        reasons.append("NO_COMPLETE_DATA")
    if run is None:
        reasons.append("NOT_CALCULATED")
    return readiness
