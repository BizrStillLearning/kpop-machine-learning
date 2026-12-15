"""Sales-prediction service (Stage 4): catalogue data -> kpop_ml features -> loaded model.

Business rules live here; ML logic (artifact checks, feature construction, prediction) lives in
``kpop_ml.inference`` and model loading/caching in ``app.ml.registry``. Nothing is written to
the database: predictions are computed on demand and not stored.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ModelUnavailableError, NotFoundError, PredictionFailedError
from app.db.models import Album, Artist, SalesObservation
from app.ml.registry import HORIZONS, ModelRegistry, ModelState
from app.schemas.api import ArtistRef
from app.schemas.prediction import (
    DatasetInfo,
    EstimateRange,
    HorizonPrediction,
    ModelInfo,
    ModelMetrics,
    ModelsStatusResponse,
    Period,
    PredictedAlbum,
    SalesPredictionResponse,
)

logger = logging.getLogger("app.prediction")

_HORIZON_DAYS = {"7d": 7, "30d": 30}


def _parse_date(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def _parse_datetime(value: Any) -> datetime | None:
    try:
        return datetime.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def model_info(state: ModelState) -> ModelInfo:
    info = ModelInfo(
        horizon=state.horizon,
        status=state.status,
        reason_code=state.reason_code,
        message=state.message,
    )
    if not state.available:
        return info
    loaded = state.model
    meta: dict[str, Any] = loaded.metadata
    dataset = meta.get("dataset") or {}
    test_split = (meta.get("split") or {}).get("test") or {}
    metrics = loaded.test_metrics
    return info.model_copy(
        update={
            "model_version": loaded.model_version,
            "artifact_label": meta.get("status"),
            "algorithm": meta.get("selected_model"),
            "trained_at": _parse_datetime(meta.get("training_date_utc")),
            "loaded_at": state.loaded_at,
            "target_source": meta.get("target_source"),
            "target_definition": meta.get("target_definition"),
            "dataset": DatasetInfo(
                name=dataset.get("name"),
                version=dataset.get("version"),
                license=dataset.get("license"),
            ),
            "test_period": Period(
                start=_parse_date(test_split.get("from")), end=_parse_date(test_split.get("to"))
            ),
            "test_metrics": ModelMetrics(**metrics) if metrics else None,
            "residual_log_quantiles": loaded.residual_quantiles,
        }
    )


def models_status(registry: ModelRegistry) -> ModelsStatusResponse:
    states = registry.states()
    available = sum(s.available for s in states.values())
    feature_status = (
        "AVAILABLE" if available == len(HORIZONS) else "PARTIAL" if available else "UNAVAILABLE"
    )
    return ModelsStatusResponse(
        feature_status=feature_status,
        models=[model_info(states[h]) for h in HORIZONS],
        checked_at=datetime.now(UTC),
    )


def _catalogue_records(
    session: Session, album: Album, artist: Artist
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The album and its artist's dated albums as dataset-contract records, plus their sales
    observations. Mapping MusicBrainz types uses the same table the dataset contract defines."""
    from kpop_ml.inference import (
        MUSICBRAINZ_ARTIST_TYPE_TO_ARTIST_TYPE,
        MUSICBRAINZ_RELEASE_TYPE_TO_ALBUM_TYPE,
    )

    album_types = MUSICBRAINZ_RELEASE_TYPE_TO_ALBUM_TYPE
    artist_type = MUSICBRAINZ_ARTIST_TYPE_TO_ARTIST_TYPE.get((artist.artist_type or "").lower())
    siblings = session.scalars(
        select(Album).where(Album.artist_id == artist.id, Album.release_date.is_not(None))
    ).all()
    rows = {a.id: a for a in siblings}
    rows[album.id] = album  # the album itself even without a date (reported as missing)
    records = [
        {
            "album_key": str(a.id),
            "artist_key": str(artist.id),
            "release_date": a.release_date,
            "album_type": album_types.get((a.release_type or "").lower()),
            "track_count": a.track_count,
            "artist_type": artist_type,
            "artist_debut_date": artist.debut_date,
        }
        for a in rows.values()
    ]
    observations = [
        {
            "album_key": str(o.album_id),
            "chart_source": o.chart_source,
            "period_start": o.period_start,
            "period_end": o.period_end,
            "sales_count": o.sales_count,
        }
        for o in session.scalars(
            select(SalesObservation).where(SalesObservation.album_id.in_(list(rows)))
        )
    ]
    return records, observations


def _unavailable_result(horizon: str, state: ModelState) -> HorizonPrediction:
    return HorizonPrediction(
        horizon=horizon,
        status="MODEL_UNAVAILABLE",
        reason_code=state.reason_code,
        message=state.message,
    )


def predict_sales(
    session: Session,
    registry: ModelRegistry,
    album_id: uuid.UUID,
    horizons: Sequence[str],
) -> SalesPredictionResponse:
    album = session.get(Album, album_id)
    if album is None:
        raise NotFoundError("Album not found", details={"album_id": str(album_id)})
    artist = session.get(Artist, album.artist_id)
    assert artist is not None  # FK guarantees it

    states = {h: registry.get(h) for h in horizons}
    if not any(s.available for s in states.values()):
        raise ModelUnavailableError(
            "No prediction model is available for the requested horizon(s).",
            details={
                "models": [
                    {"horizon": h, "reason_code": s.reason_code, "message": s.message}
                    for h, s in states.items()
                ]
            },
        )

    from kpop_ml.inference import InferenceInputError, predict, prepare_features

    records, observations = _catalogue_records(session, album, artist)
    results: list[HorizonPrediction] = []
    for horizon in horizons:
        state = states[horizon]
        if not state.available:
            results.append(_unavailable_result(horizon, state))
            continue
        loaded = state.model
        window = (
            Period(
                start=album.release_date,
                end=album.release_date + timedelta(days=_HORIZON_DAYS[horizon] - 1),
            )
            if album.release_date
            else None
        )
        try:
            prepared = prepare_features(
                records,
                observations,
                album_key=str(album.id),
                horizon=horizon,
                target_source=loaded.target_source,
            )
        except InferenceInputError as exc:
            results.append(
                HorizonPrediction(
                    horizon=horizon,
                    status="INSUFFICIENT_DATA",
                    target_window=window,
                    model_version=loaded.model_version,
                    target_source=loaded.target_source,
                    reason_code=exc.code,
                    message=exc.message,
                    missing_inputs=exc.missing,
                )
            )
            continue
        try:
            prediction = predict(loaded, prepared)
        except Exception as exc:
            logger.error(
                "prediction failed",
                extra={
                    "horizon": horizon,
                    "model_version": loaded.model_version,
                    "error_type": type(exc).__name__,
                },
            )
            raise PredictionFailedError(
                "The model could not produce a prediction.", details={"horizon": horizon}
            ) from exc
        estimate_range = (
            EstimateRange(lower=round(prediction.lower), upper=round(prediction.upper))
            if prediction.lower is not None and prediction.upper is not None
            else None
        )
        results.append(
            HorizonPrediction(
                horizon=horizon,
                status="OK",
                target_window=window,
                estimated_sales=round(prediction.estimated_sales),
                estimate_range=estimate_range,
                model_version=loaded.model_version,
                target_source=loaded.target_source,
                missing_optional_inputs=prepared.missing_optional_inputs,
                inputs=prepared.feature_values(),
            )
        )

    return SalesPredictionResponse(
        album=PredictedAlbum(
            id=album.id,
            title=album.title,
            artist=ArtistRef(id=artist.id, name=artist.name, artist_type=artist.artist_type),
            release_type=album.release_type,
            release_date=album.release_date,
        ),
        predicted_at=datetime.now(UTC),
        results=results,
    )
