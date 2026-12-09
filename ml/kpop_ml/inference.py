"""Stage 4 inference helpers shared with the backend API.

Two responsibilities, both kept here so the API never re-implements ML logic:

1. :func:`load_artifact` loads one Phase 3 artifact directory (``model.joblib`` +
   ``metadata.json``) and refuses anything that is not safe to serve: wrong horizon, not
   trained, promotion gate not passed, feature schema or scikit-learn version mismatch,
   or a checksum that does not match the metadata.
2. :func:`prepare_features` turns catalogue records (the album, its artist's other albums and
   their release-aligned sales observations) into the exact feature row used in training,
   via :func:`kpop_ml.targets.build_targets` and :func:`kpop_ml.features.build_inference_features`.

``joblib`` files are pickles: loading one executes code. Only load artifacts from a directory
the operator controls. The SHA-256 check detects corruption or an accidental swap, it is not
an authenticity guarantee.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn

from .dataset import ALBUM_TYPES, HORIZONS, TARGET_SOURCES, sha256_file
from .features import FEATURE_SCHEMA_VERSION, FEATURES, build_inference_features
from .targets import build_targets

ARTIFACT_FILE = "model.joblib"
METADATA_FILE = "metadata.json"

#: MusicBrainz release-group primary type -> dataset ``album_type`` (RECOMMENDED mapping).
#: A training dataset exported from the application database must use the same mapping.
MUSICBRAINZ_RELEASE_TYPE_TO_ALBUM_TYPE = {
    "album": "full",
    "ep": "mini",
    "single": "single",
    "broadcast": "other",
    "other": "other",
}
#: MusicBrainz artist type -> dataset ``artist_type`` (RECOMMENDED mapping).
MUSICBRAINZ_ARTIST_TYPE_TO_ARTIST_TYPE = {
    "group": "group",
    "person": "soloist",
    "orchestra": "other",
    "choir": "other",
    "character": "other",
    "other": "other",
}

_REQUIRED_METADATA = (
    "model_version",
    "run_id",
    "target_horizon",
    "target_source",
    "feature_list",
    "feature_schema_version",
    "library_versions",
    "result_status",
    "artifact_sha256",
    "promotion_gate",
    "selected_model",
)
#: Features whose absence only lowers quality (the pipeline imputes them as in training).
OPTIONAL_INPUTS = {
    "track_count": "track_count",
    "career_days": "artist_debut_date",
    "artist_type": "artist_type",
}


class ArtifactError(Exception):
    """The artifact cannot be served. ``code`` is machine-readable, ``message`` is safe to show."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class InferenceInputError(Exception):
    """Required input data for a prediction is missing (never filled with invented values)."""

    def __init__(self, code: str, message: str, missing: list[str] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.missing = missing or []


class PredictionError(Exception):
    """The model ran but did not produce a usable number."""


@dataclass(frozen=True)
class LoadedModel:
    horizon: str
    model: Any
    metadata: dict[str, Any]
    artifact_dir: Path

    @property
    def model_version(self) -> str:
        return str(self.metadata["model_version"])

    @property
    def target_source(self) -> str:
        return str(self.metadata["target_source"])

    @property
    def residual_quantiles(self) -> dict[str, float] | None:
        q = self.metadata.get("residual_quantiles_validation")
        if isinstance(q, dict) and {"log_p10", "log_p90"} <= set(q):
            return {k: float(v) for k, v in q.items()}
        return None

    @property
    def test_metrics(self) -> dict[str, Any] | None:
        selected = self.metadata.get("selected_model")
        exp = (self.metadata.get("experiments") or {}).get(selected) or {}
        metrics = exp.get("test")
        return metrics if isinstance(metrics, dict) else None


def load_artifact(path: Path, horizon: str) -> LoadedModel:
    """Validate and load one artifact directory. Raises :class:`ArtifactError`."""
    if horizon not in HORIZONS:
        raise ArtifactError("UNKNOWN_HORIZON", f"unknown horizon {horizon!r}")
    meta_path, model_path = path / METADATA_FILE, path / ARTIFACT_FILE
    if not path.is_dir() or not meta_path.is_file():
        raise ArtifactError("ARTIFACT_NOT_FOUND", f"no {METADATA_FILE} in the configured path")
    try:
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ArtifactError("METADATA_INVALID", "metadata.json is not valid JSON") from exc
    if not isinstance(metadata, dict):
        raise ArtifactError("METADATA_INVALID", "metadata.json must be a JSON object")

    if metadata.get("result_status") == "INSUFFICIENT_DATA":
        raise ArtifactError(
            "NOT_TRAINED", "the Phase 3 run reported INSUFFICIENT_DATA; no model was trained"
        )
    missing = [k for k in _REQUIRED_METADATA if k not in metadata]
    if missing:
        raise ArtifactError("METADATA_INVALID", f"metadata.json lacks field(s): {missing}")
    if metadata["target_horizon"] != horizon:
        raise ArtifactError(
            "HORIZON_MISMATCH",
            f"artifact is for horizon {metadata['target_horizon']!r}, configured as {horizon!r}",
        )
    if metadata["result_status"] != "TRAINED":
        raise ArtifactError("NOT_TRAINED", "artifact result_status is not TRAINED")
    if metadata["target_source"] not in TARGET_SOURCES:
        raise ArtifactError("METADATA_INVALID", "unknown target_source")
    if (
        list(metadata["feature_list"]) != list(FEATURES)
        or metadata["feature_schema_version"] != FEATURE_SCHEMA_VERSION
    ):
        raise ArtifactError(
            "FEATURE_SCHEMA_MISMATCH",
            "artifact was trained with a different feature schema than this kpop_ml version",
        )
    gate = metadata["promotion_gate"] if isinstance(metadata["promotion_gate"], dict) else {}
    if (
        gate.get("eligible_for_phase4_review") is not True
        or gate.get("feature_cutoff_enforced") is not True
    ):
        raise ArtifactError(
            "PROMOTION_GATE_NOT_PASSED",
            "the model did not beat both baselines on the temporal test set (MODEL_EVALUATION §4)",
        )
    trained_with = (metadata["library_versions"] or {}).get("scikit-learn")
    if trained_with != sklearn.__version__:
        raise ArtifactError(
            "LIBRARY_VERSION_MISMATCH",
            f"artifact needs scikit-learn {trained_with}, runtime has {sklearn.__version__}",
        )
    if not model_path.is_file():
        raise ArtifactError("ARTIFACT_NOT_FOUND", f"no {ARTIFACT_FILE} in the configured path")
    if sha256_file(model_path) != str(metadata["artifact_sha256"]).lower():
        raise ArtifactError(
            "CHECKSUM_MISMATCH", "model.joblib does not match artifact_sha256 in metadata.json"
        )
    try:
        model = joblib.load(model_path)
    except Exception as exc:  # corrupted file, missing class, ...
        raise ArtifactError("LOAD_FAILED", "model.joblib could not be loaded") from exc
    if not callable(getattr(model, "predict", None)):
        raise ArtifactError("LOAD_FAILED", "loaded object has no predict()")
    return LoadedModel(horizon, model, metadata, path)


# ---------------------------------------------------------------------------------------------
# Features
# ---------------------------------------------------------------------------------------------
@dataclass
class PreparedFeatures:
    row: pd.DataFrame  # META_COLUMNS + FEATURES, one row
    missing_optional_inputs: list[str] = field(default_factory=list)
    prior_releases: int = 0
    priors_with_sales_data: int = 0

    def feature_values(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for name in FEATURES:
            value = self.row.iloc[0][name]
            if value is None or (isinstance(value, float) and math.isnan(value)):
                out[name] = None
            elif isinstance(value, (np.floating, float)):
                out[name] = float(value)
            else:
                out[name] = str(value)
        return out


def _albums_frame(albums: list[dict[str, Any]]) -> pd.DataFrame:
    """Normalise catalogue records exactly like :func:`kpop_ml.dataset.validate_frame`."""
    df = pd.DataFrame(
        albums,
        columns=[
            "album_key",
            "artist_key",
            "release_date",
            "album_type",
            "track_count",
            "artist_type",
            "artist_debut_date",
        ],
    )
    df["album_key"] = df["album_key"].astype(str)
    df["artist_key"] = df["artist_key"].astype(str)
    df["release_date"] = pd.to_datetime(df["release_date"])
    df["artist_debut_date"] = pd.to_datetime(df["artist_debut_date"])
    df["track_count"] = pd.to_numeric(df["track_count"]).astype("Float64").astype(float)
    for col in ("album_type", "artist_type"):
        text = df[col].astype("string").str.strip().str.lower()
        df[col] = text.mask(text == "")
    return df


def prepare_features(
    albums: list[dict[str, Any]],
    observations: list[dict[str, Any]],
    *,
    album_key: str,
    horizon: str,
    target_source: str,
) -> PreparedFeatures:
    """Build the feature row for ``album_key`` at its release date (T0).

    ``albums``: the album and its artist's other albums, as dataset-contract records
    (``album_key``, ``artist_key``, ``release_date``, ``album_type``, ``track_count``,
    ``artist_type``, ``artist_debut_date``). Albums without a release date cannot be placed in
    time and must be left out by the caller.
    ``observations``: sales observations of those albums (``album_key``, ``chart_source``,
    ``period_start``, ``period_end``, ``sales_count``); only release-aligned windows of
    ``target_source`` are used, exactly as in training.
    """
    target = next((a for a in albums if str(a["album_key"]) == album_key), None)
    if target is None or target.get("release_date") is None:
        raise InferenceInputError(
            "RELEASE_DATE_MISSING",
            "the album has no full release date, so T0 and calendar features are unknown",
            ["release_date"],
        )
    df = _albums_frame(albums)
    own = df[df["album_key"] == album_key].iloc[0]
    if pd.isna(own["album_type"]) or own["album_type"] not in ALBUM_TYPES:
        raise InferenceInputError(
            "ALBUM_TYPE_MISSING",
            "the album has no release type that maps to full/mini/single/other",
            ["album_type"],
        )

    obs = pd.DataFrame(
        observations,
        columns=["album_key", "chart_source", "period_start", "period_end", "sales_count"],
    )
    obs["album_key"] = obs["album_key"].astype(str)
    t0 = own["release_date"]
    prior_keys = set(df.loc[df["release_date"] < t0, "album_key"])
    # The album's own sales are never an input; drop them before building targets.
    obs = obs[obs["album_key"] != album_key]
    try:
        with_targets, _report = build_targets(df, obs, target_source)
    except ValueError as exc:
        raise InferenceInputError(
            "SALES_HISTORY_CONFLICT",
            "stored sales observations for this artist conflict with each other",
        ) from exc

    source_obs = obs[obs["chart_source"].astype(str).str.strip().str.lower() == target_source]
    priors_with_data = len(prior_keys & set(source_obs["album_key"]))
    if prior_keys and priors_with_data == 0:
        raise InferenceInputError(
            "SALES_HISTORY_MISSING",
            f"the artist has {len(prior_keys)} earlier release(s) but no {target_source} sales "
            "observations are stored for any of them; the model's sales-history features "
            "would be unknown",
            ["prev_log_sales", "artist_mean_log_sales"],
        )

    row = build_inference_features(with_targets, horizon, album_key)
    missing_optional = [
        source_name
        for feature, source_name in OPTIONAL_INPUTS.items()
        if pd.isna(row.iloc[0][feature])
    ]
    return PreparedFeatures(
        row=row,
        missing_optional_inputs=missing_optional,
        prior_releases=len(prior_keys),
        priors_with_sales_data=priors_with_data,
    )


# ---------------------------------------------------------------------------------------------
# Prediction
# ---------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Prediction:
    estimated_sales: float
    lower: float | None
    upper: float | None
    log_prediction: float


def predict(loaded: LoadedModel, features: PreparedFeatures) -> Prediction:
    """Predict raw sales from the log1p model output (negative outputs clipped to 0, as in
    evaluation). The band applies the validation residual quantiles p10/p90 when recorded."""
    X = features.row[list(FEATURES)]
    raw = np.asarray(loaded.model.predict(X), dtype=float).ravel()
    if raw.size != 1 or not np.isfinite(raw[0]):
        raise PredictionError("model returned no finite prediction")
    log_pred = max(float(raw[0]), 0.0)
    q = loaded.residual_quantiles
    lower = upper = None
    if q is not None:
        lower = float(np.expm1(max(log_pred + q["log_p10"], 0.0)))
        upper = float(np.expm1(max(log_pred + q["log_p90"], 0.0)))
    return Prediction(float(np.expm1(log_pred)), lower, upper, log_pred)
