"""Metrics (MODEL_EVALUATION §1) and segment analysis (§3). Inputs are raw sales counts."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

VOLUME_BINS = (0, 10_000, 100_000, 500_000, math.inf)
VOLUME_LABELS = ("<10k", "10k-100k", "100k-500k", ">500k")


def _r2(y_true: np.ndarray, y_pred: np.ndarray) -> float | None:
    return float(r2_score(y_true, y_pred)) if y_true.size >= 2 else None


def regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, Any]:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.clip(np.asarray(y_pred, dtype=float), 0.0, None)
    if y_true.size == 0:
        return {"n": 0}
    log_true, log_pred = np.log1p(y_true), np.log1p(y_pred)
    positive = y_true > 0
    ape = np.abs(y_pred[positive] - y_true[positive]) / y_true[positive]
    return {
        "n": int(y_true.size),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(math.sqrt(mean_squared_error(y_true, y_pred))),
        "r2": _r2(y_true, y_pred),
        "rmsle": float(math.sqrt(mean_squared_error(log_true, log_pred))),
        "r2_log": _r2(log_true, log_pred),
        "mape": float(np.mean(ape)) if ape.size else None,
        "mdape": float(np.median(ape)) if ape.size else None,
    }


def segment_metrics(frame: pd.DataFrame, y_pred: np.ndarray) -> dict[str, dict[str, Any]]:
    """Per-segment metrics. ``frame`` must carry target, is_debut, album_type, release_date."""
    data = frame.assign(pred=np.asarray(y_pred, dtype=float))
    segments: dict[str, pd.Series] = {
        "volume": pd.cut(
            data["target"], bins=VOLUME_BINS, labels=VOLUME_LABELS, right=False
        ).astype("string"),
        "artist_status": data["is_debut"].map({1.0: "debut", 0.0: "comeback"}),
        "album_type": data["album_type"].astype("string"),
        "quarter": data["release_date"].dt.to_period("Q").astype("string"),
    }
    out: dict[str, dict[str, Any]] = {}
    for name, keys in segments.items():
        out[name] = {
            str(key): regression_metrics(part["target"].to_numpy(), part["pred"].to_numpy())
            for key, part in data.groupby(keys, dropna=False, observed=True)
        }
    return out


def residual_quantiles(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float] | None:
    """Empirical log-residual quantiles, the basis for an uncertainty band (§4.4)."""
    if len(y_true) < 10:
        return None
    resid = np.log1p(np.asarray(y_true, float)) - np.log1p(np.clip(y_pred, 0, None))
    p10, p50, p90 = np.quantile(resid, [0.1, 0.5, 0.9])
    return {"log_p10": float(p10), "log_p50": float(p50), "log_p90": float(p90)}
