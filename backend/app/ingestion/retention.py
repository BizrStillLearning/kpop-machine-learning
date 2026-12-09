"""YouTube raw-statistics retention logic (job is DISABLED until compliance is approved).

Status rules (docs/SYSTEM_ARCHITECTURE.md §3.3):
- VALID  -> STALE   when fetched_at is older than the freshness threshold (default 7 days).
- any    -> deleted when the row reached expires_at (<= fetched_at + 30 days) — EXPIRED rows are
  removed, not kept.

`dry_run=True` (default) only counts what would change. Spotify rows are never touched.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.db.enums import DataStatus, Platform
from app.db.models import ExternalPlatformMetric as M

DEFAULT_STALE_AFTER = timedelta(days=7)
MAX_RETENTION = timedelta(days=30)


@dataclass(frozen=True)
class RetentionResult:
    marked_stale: int
    deleted_expired: int
    dry_run: bool


def apply_youtube_retention(
    session: Session,
    now: datetime,
    *,
    stale_after: timedelta = DEFAULT_STALE_AFTER,
    dry_run: bool = True,
) -> RetentionResult:
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    expired = (M.platform == Platform.YOUTUBE.value) & or_(
        M.expires_at <= now, M.fetched_at <= now - MAX_RETENTION
    )
    stale = (
        (M.platform == Platform.YOUTUBE.value)
        & (M.data_status == DataStatus.VALID.value)
        & (M.fetched_at <= now - stale_after)
        & (M.expires_at > now)
        & (M.fetched_at > now - MAX_RETENTION)
    )
    if dry_run:
        n_expired = session.execute(select(func.count()).select_from(M).where(expired)).scalar_one()
        n_stale = session.execute(select(func.count()).select_from(M).where(stale)).scalar_one()
        return RetentionResult(int(n_stale), int(n_expired), True)

    n_expired = session.execute(delete(M).where(expired)).rowcount or 0  # type: ignore[attr-defined]
    stale_update = update(M).where(stale).values(data_status=DataStatus.STALE.value)
    n_stale = session.execute(stale_update).rowcount or 0  # type: ignore[attr-defined]
    return RetentionResult(n_stale, n_expired, False)
