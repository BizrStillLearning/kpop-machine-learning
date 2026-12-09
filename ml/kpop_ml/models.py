"""Baselines and candidate models. All models predict ``log1p(sales)``.

Preprocessing (imputation, encoding, scaling) lives inside each sklearn ``Pipeline`` so it is
fitted on training folds only (MODEL_DOCUMENTATION §5.2).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .features import CATEGORICAL_FEATURES, NUMERIC_FEATURES

# Simplest first: used for the Occam's-razor tie-break during model selection.
COMPLEXITY_ORDER = ("ridge", "random_forest", "hist_gradient_boosting")


class HeuristicBaseline(RegressorMixin, BaseEstimator):
    """Previous album's log-sales of the same artist; otherwise the training median
    of debut albums of the same album type (then all debuts, then all albums)."""

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> HeuristicBaseline:
        y = np.asarray(y, dtype=float)
        frame = X[["album_type", "is_debut"]].assign(y=y)
        debut = frame[frame["is_debut"] == 1.0]
        medians = debut.groupby("album_type")["y"].median()
        self.by_type_: dict[str, float] = {str(k): float(v) for k, v in medians.items()}
        self.debut_median_ = float(debut["y"].median()) if len(debut) else float(np.median(y))
        self.overall_median_ = float(np.median(y))
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        fallback = X["album_type"].map(self.by_type_).astype(float)
        fallback = fallback.fillna(self.debut_median_).fillna(self.overall_median_)
        return X["prev_log_sales"].astype(float).fillna(fallback).to_numpy()


def _categorical(dense: bool) -> Pipeline:
    return Pipeline(
        [
            ("impute", SimpleImputer(strategy="constant", fill_value="unknown")),
            (
                "onehot",
                OneHotEncoder(
                    handle_unknown="infrequent_if_exist",
                    min_frequency=5,  # rare categories grouped, learned on training data only
                    sparse_output=not dense,
                ),
            ),
        ]
    )


def _preprocessor(*, scale: bool, impute_numeric: bool, dense: bool) -> ColumnTransformer:
    numeric_steps: list[tuple[str, Any]] = []
    if impute_numeric:
        numeric_steps.append(("impute", SimpleImputer(strategy="median", add_indicator=True)))
    if scale:
        numeric_steps.append(("scale", StandardScaler()))
    numeric: Any = Pipeline(numeric_steps) if numeric_steps else "passthrough"
    return ColumnTransformer(
        [
            ("num", numeric, list(NUMERIC_FEATURES)),
            ("cat", _categorical(dense), list(CATEGORICAL_FEATURES)),
        ],
        sparse_threshold=0.0 if dense else 0.3,
    )


@dataclass(frozen=True)
class Candidate:
    name: str
    pipeline: Pipeline
    param_grid: list[dict[str, Any]] = field(default_factory=lambda: [{}])


def _grid(spec: dict[str, list[Any]]) -> list[dict[str, Any]]:
    combos: list[dict[str, Any]] = [{}]
    for key, values in spec.items():
        combos = [{**c, key: v} for c in combos for v in values]
    return combos


def make_candidates(seed: int, grids: dict[str, dict[str, list[Any]]]) -> list[Candidate]:
    pipelines = {
        "ridge": Pipeline(
            [
                ("prep", _preprocessor(scale=True, impute_numeric=True, dense=False)),
                ("model", Ridge()),
            ]
        ),
        "random_forest": Pipeline(
            [
                ("prep", _preprocessor(scale=False, impute_numeric=True, dense=True)),
                ("model", RandomForestRegressor(n_estimators=300, random_state=seed, n_jobs=1)),
            ]
        ),
        "hist_gradient_boosting": Pipeline(
            [
                # native NaN support: numeric columns pass through un-imputed
                ("prep", _preprocessor(scale=False, impute_numeric=False, dense=True)),
                ("model", HistGradientBoostingRegressor(random_state=seed)),
            ]
        ),
    }
    return [
        Candidate(
            name,
            pipelines[name],
            _grid({f"model__{k}": v for k, v in grids.get(name, {}).items()}),
        )
        for name in COMPLEXITY_ORDER
        if name in grids
    ]
