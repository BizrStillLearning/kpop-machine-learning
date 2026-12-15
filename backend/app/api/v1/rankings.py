from __future__ import annotations

import math
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_session, settings_dep
from app.core.config import Settings
from app.db.models import MonthlyRanking, RankingRun
from app.schemas.api import (
    YOUTUBE_DISABLED_NOTE,
    MonthlyRankingResponse,
    RankingAvailability,
    RankingItem,
    RankingPage,
    RankingRunOut,
)
from app.services.catalog import summaries_by_id
from app.services.ranking import (
    current_period_month,
    data_readiness,
    latest_run,
    pending_decisions,
)

router = APIRouter(prefix="/rankings", tags=["rankings"])
MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"


def _page(session: Session, run: RankingRun, score_type: str, page: int, limit: int) -> RankingPage:
    where = (MonthlyRanking.ranking_run_id == run.id, MonthlyRanking.score_type == score_type)
    total = session.execute(select(func.count()).where(*where)).scalar_one()
    rows = (
        session.execute(
            select(MonthlyRanking)
            .where(*where)
            .order_by(MonthlyRanking.rank_position, MonthlyRanking.album_id)
            .offset((page - 1) * limit)
            .limit(limit)
        )
        .scalars()
        .all()
    )
    summaries = summaries_by_id(session, [r.album_id for r in rows])
    items = [
        RankingItem(
            rank_position=r.rank_position,
            score_type=r.score_type,
            composite_score=float(r.composite_score),
            spotify_percentile=float(r.spotify_percentile)
            if r.spotify_percentile is not None
            else None,
            youtube_percentile=float(r.youtube_percentile)
            if r.youtube_percentile is not None
            else None,
            effective_weights=r.effective_weights,
            available_sources=[
                s
                for s, v in (("spotify", r.spotify_percentile), ("youtube", r.youtube_percentile))
                if v is not None
            ],
            album=summaries[r.album_id],
        )
        for r in rows
    ]
    return RankingPage(
        page=page,
        limit=limit,
        total_items=total,
        total_pages=math.ceil(total / limit) if total else 0,
        items=items,
    )


def _empty_page(page: int, limit: int) -> RankingPage:
    return RankingPage(page=page, limit=limit, total_items=0, total_pages=0, items=[])


@router.get("/monthly", response_model=MonthlyRankingResponse)
def monthly_ranking(
    session: Session = Depends(get_session),
    settings: Settings = Depends(settings_dep),
    month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None,
    status: Literal["mtd", "finalized"] | None = None,
    include_partial: bool = False,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> MonthlyRankingResponse:
    period = month or current_period_month()
    run = latest_run(session, period, status)
    pending = pending_decisions(settings)
    yt_enabled = settings.youtube_compliance_approved

    notes: list[str] = []
    if not yt_enabled:
        notes.append(YOUTUBE_DISABLED_NOTE)
        notes.append(
            "Without YouTube data no album can satisfy Complete Data Default, so the main "
            "ranking stays empty. Weights remain 50% Spotify / 50% YouTube."
        )
    if pending:
        notes.append("Ranking calculation is blocked until pending methodology decisions are made.")
    if run is None:
        notes.append(f"No ranking has been calculated for {period}.")

    return MonthlyRankingResponse(
        period_month=period,
        ranking_run=(
            RankingRunOut(
                id=run.id,
                period_month=run.period_month,
                ranking_status=run.ranking_status,
                ranking_definition=run.ranking_definition,
                weights_used=run.weights_used,
                normalization_method=run.normalization_method,
                missing_data_policy=run.missing_data_policy,
                config_version=run.config_version,
                total_albums_evaluated=run.total_albums_evaluated,
                calculated_at=run.calculated_at,
            )
            if run
            else None
        ),
        availability=RankingAvailability(
            youtube_integration="ENABLED" if yt_enabled else "DISABLED_PENDING_COMPLIANCE",
            ranking_engine="BLOCKED_PENDING_DECISIONS" if pending else "READY",
            pending_decisions=pending,
            notes=notes,
            data_readiness=data_readiness(session, settings, period, run),
        ),
        main_ranking=_page(session, run, "COMPLETE", page, limit)
        if run
        else _empty_page(page, limit),
        partial_ranking=(
            (_page(session, run, "PARTIAL_SCORE", page, limit) if run else _empty_page(page, limit))
            if include_partial
            else None
        ),
    )
