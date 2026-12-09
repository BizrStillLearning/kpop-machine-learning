from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import get_session, settings_dep
from app.core.config import Settings
from app.ingestion.runs import last_successful_ingestion
from app.integrations.youtube import INTEGRATION_STATUS as YT_DISABLED
from app.schemas.api import DatabaseHealth, HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, responses={503: {"model": HealthResponse}})
def health(
    session: Session = Depends(get_session), settings: Settings = Depends(settings_dep)
) -> JSONResponse:
    try:
        last = last_successful_ingestion(session)
        db_ok = True
    except Exception:
        last, db_ok = None, False
    body = HealthResponse(
        status="ok" if db_ok else "degraded",
        database=DatabaseHealth(status="ok" if db_ok else "unavailable"),
        last_successful_ingestion_at=last,
        integrations={
            "musicbrainz": "CONFIGURED" if settings.musicbrainz_user_agent else "NOT_CONFIGURED",
            "spotify": "CONFIGURED" if settings.spotify_configured else "NOT_CONFIGURED",
            "youtube": "ENABLED" if settings.youtube_compliance_approved else YT_DISABLED,
        },
        checked_at=datetime.now(UTC),
    )
    return JSONResponse(body.model_dump(mode="json"), status_code=200 if db_ok else 503)
