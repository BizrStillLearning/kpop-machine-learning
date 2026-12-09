"""Contracts for the Stage 4 sales-prediction endpoints (docs/API_SPECIFICATION.md §3)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.api import ArtistRef

Horizon = Literal["7d", "30d"]
DEFAULT_HORIZONS: tuple[Horizon, ...] = ("7d", "30d")

PREDICTION_DISCLAIMER = (
    "Model estimate of physical album sales in the first 7 or 30 days after release, for one "
    "chart source. It is not an actual sales figure. Models are research artifacts "
    "(RESEARCH_ONLY) and the range shows the model's historical error, not a guarantee."
)
PREDICTION_LIMITATIONS = [
    "Predictions use only information available at release (T0): artist history, album type, "
    "release calendar and earlier release-aligned sales. Post-release signals are never used.",
    "Sudden events are not captured: surprise fansign/video-call campaigns, viral moments, "
    "restock or distribution delays, controversies or member changes.",
    "7-day and 30-day totals are release-aligned windows, not calendar-week or calendar-month "
    "chart totals.",
    "Quality depends on stored sales history; albums of artists whose earlier sales are not "
    "stored are not predicted.",
]


class ModelMetrics(BaseModel):
    n: int | None = None
    mae: float | None = None
    rmse: float | None = None
    r2: float | None = None
    rmsle: float | None = None
    r2_log: float | None = None
    mape: float | None = Field(default=None, description="Fraction (0.25 = 25%).")
    mdape: float | None = Field(default=None, description="Fraction (0.25 = 25%).")


class DatasetInfo(BaseModel):
    name: str | None
    version: str | None
    license: str | None


class Period(BaseModel):
    start: date | None = None
    end: date | None = None


class ModelInfo(BaseModel):
    horizon: Horizon
    status: Literal["AVAILABLE", "UNAVAILABLE"]
    reason_code: str | None = None
    message: str | None = None
    model_version: str | None = None
    artifact_label: str | None = Field(default=None, description="Always RESEARCH_ONLY.")
    algorithm: str | None = None
    trained_at: datetime | None = None
    loaded_at: datetime | None = None
    target_source: str | None = None
    target_definition: str | None = None
    dataset: DatasetInfo | None = None
    test_period: Period | None = None
    test_metrics: ModelMetrics | None = None
    residual_log_quantiles: dict[str, float] | None = Field(
        default=None, description="Validation log-residual quantiles behind the estimate range."
    )


class ModelsStatusResponse(BaseModel):
    feature_status: Literal["AVAILABLE", "PARTIAL", "UNAVAILABLE"]
    models: list[ModelInfo]
    disclaimer: str = PREDICTION_DISCLAIMER
    limitations: list[str] = PREDICTION_LIMITATIONS
    checked_at: datetime


class SalesPredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    album_id: uuid.UUID
    horizons: list[Horizon] = Field(default_factory=lambda: list(DEFAULT_HORIZONS), min_length=1)

    @field_validator("horizons")
    @classmethod
    def _unique(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("horizons must not contain duplicates")
        return value


class EstimateRange(BaseModel):
    lower: int
    upper: int
    method: str = "p10–p90 of the model's validation log residuals"


class HorizonPrediction(BaseModel):
    horizon: Horizon
    status: Literal["OK", "MODEL_UNAVAILABLE", "INSUFFICIENT_DATA"]
    target_window: Period | None = Field(
        default=None, description="Release-aligned window [T0, T0+h-1] being estimated."
    )
    estimated_sales: int | None = None
    estimate_range: EstimateRange | None = None
    model_version: str | None = None
    target_source: str | None = None
    reason_code: str | None = None
    message: str | None = None
    missing_inputs: list[str] = Field(default_factory=list)
    missing_optional_inputs: list[str] = Field(
        default_factory=list,
        description="Inputs that were unknown and imputed by the model pipeline, as in training.",
    )
    inputs: dict[str, float | str | None] | None = Field(
        default=None, description="Feature values the model received (null = unknown)."
    )


class PredictedAlbum(BaseModel):
    id: uuid.UUID
    title: str
    artist: ArtistRef
    release_type: str | None
    release_date: date | None


class SalesPredictionResponse(BaseModel):
    album: PredictedAlbum
    predicted_at: datetime
    results: list[HorizonPrediction]
    disclaimer: str = PREDICTION_DISCLAIMER
    limitations: list[str] = PREDICTION_LIMITATIONS
