"""Integration status (never returns credentials) and token-protected sync triggers."""

from __future__ import annotations

import hmac
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, Header
from sqlalchemy.orm import Session

from app.api.deps import get_session, settings_dep
from app.core.config import Settings
from app.core.errors import AppError, IntegrationDisabledError, NotFoundError
from app.db.session import make_session_factory
from app.schemas.api import IntegrationStatusResponse, SyncJobAccepted
from app.services.integration_status import integration_status

logger = logging.getLogger(__name__)
router = APIRouter(tags=["integrations"])

#: Jobs that may be triggered over HTTP. YouTube and ranking jobs are deliberately excluded.
SYNC_JOBS = frozenset(
    {
        "catalog_sync",
        "album_catalog_sync",
        "spotify_catalog_sync",
        "musicbrainz_sync",
        "spotify_snapshot",
    }
)


class UnauthorizedError(AppError):
    code = "UNAUTHORIZED"
    status_code = 401


@router.get("/integrations/status", response_model=IntegrationStatusResponse)
def get_integration_status(
    session: Session = Depends(get_session), settings: Settings = Depends(settings_dep)
) -> IntegrationStatusResponse:
    return integration_status(session, settings)


def _run_in_background(name: str, settings: Settings) -> None:
    from app.jobs.runner import run_job

    outcome = run_job(name, settings, make_session_factory())
    logger.info("sync job finished", extra={"job": name, "status": outcome.status.value})


@router.post("/sync/jobs/{name}", response_model=SyncJobAccepted, status_code=202)
def trigger_sync(
    name: str,
    background: BackgroundTasks,
    settings: Settings = Depends(settings_dep),
    authorization: str | None = Header(default=None),
) -> SyncJobAccepted:
    expected = settings.sync_api_token.get_secret_value()
    if not expected:
        raise IntegrationDisabledError("sync endpoint is disabled (SYNC_API_TOKEN is not set)")
    given = (authorization or "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(given.encode(), expected.encode()):
        raise UnauthorizedError("missing or invalid bearer token")
    if name not in SYNC_JOBS:
        raise NotFoundError(f"job {name!r} cannot be triggered over HTTP")
    # run_job still enforces SCHEDULER_ENABLED_JOBS and the per-job advisory lock.
    background.add_task(_run_in_background, name, settings)
    return SyncJobAccepted(job=name)
