"""Stage 4 endpoints: model status and album sales prediction (7d / 30d)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_session
from app.ml.registry import ModelRegistry
from app.schemas.api import ErrorResponse
from app.schemas.prediction import (
    ModelsStatusResponse,
    SalesPredictionRequest,
    SalesPredictionResponse,
)
from app.services.prediction import models_status, predict_sales

router = APIRouter(tags=["predictions"])


def get_model_registry(request: Request) -> ModelRegistry:
    registry: ModelRegistry = request.app.state.model_registry
    return registry


@router.get("/models/active", response_model=ModelsStatusResponse)
def get_active_models(
    registry: ModelRegistry = Depends(get_model_registry),
) -> ModelsStatusResponse:
    return models_status(registry)


@router.post(
    "/predictions/sales",
    response_model=SalesPredictionResponse,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def post_sales_prediction(
    body: SalesPredictionRequest,
    session: Session = Depends(get_session),
    registry: ModelRegistry = Depends(get_model_registry),
) -> SalesPredictionResponse:
    return predict_sales(session, registry, body.album_id, body.horizons)
