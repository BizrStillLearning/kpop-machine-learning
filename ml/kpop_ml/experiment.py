"""Experiment runner: one independent model per horizon (MODEL_DOCUMENTATION §1, CONFIRMED).

Flow per horizon: features → sample-size gate → temporal split with embargo →
per-candidate tuning with expanding-window CV inside train → selection on validation
(lowest RMSLE, Occam tie-break) → single refit on train+val → one evaluation on test →
promotion-gate check vs. both baselines → artifacts.

Artifacts are always labelled ``RESEARCH_ONLY``. Passing the gate only makes a model
*eligible for Phase 4 review*; it never makes it production-ready.
"""

from __future__ import annotations

import json
import platform
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone

from . import __version__
from .dataset import HORIZONS, DatasetManifest, sha256_file
from .evaluation import regression_metrics, residual_quantiles, segment_metrics
from .features import FEATURE_SCHEMA_VERSION, FEATURES, build_features
from .models import COMPLEXITY_ORDER, HeuristicBaseline, make_candidates
from .splits import expanding_folds, temporal_split

DEFAULT_CONFIG: dict[str, Any] = {
    "seed": 42,
    "train_frac": 0.70,
    "val_frac": 0.15,
    "cv_folds": 3,
    # RECOMMENDED minimums (not owner-confirmed). Below these, results are not interpretable.
    "min_rows_per_horizon": 300,
    "min_eval_rows": 30,
    "occam_tolerance": 0.02,
    "grids": {
        "ridge": {"alpha": [0.1, 1.0, 10.0]},
        "random_forest": {"min_samples_leaf": [1, 5], "max_features": [1.0, 0.5]},
        "hist_gradient_boosting": {
            "learning_rate": [0.05, 0.1],
            "max_leaf_nodes": [15, 31],
            "min_samples_leaf": [10, 20],
        },
    },
}


def load_config(path: Path | None) -> dict[str, Any]:
    config = json.loads(json.dumps(DEFAULT_CONFIG))
    if path is not None:
        override = json.loads(path.read_text(encoding="utf-8"))
        unknown = set(override) - set(config)
        if unknown:
            raise ValueError(f"unknown config key(s): {sorted(unknown)}")
        config.update(override)
    return config


@dataclass
class HorizonResult:
    horizon: str
    status: str  # TRAINED | INSUFFICIENT_DATA
    detail: dict[str, Any] = field(default_factory=dict)
    artifact_dir: Path | None = None


def _log(y: pd.Series | np.ndarray) -> np.ndarray:
    return np.log1p(np.asarray(y, dtype=float))


def _rmsle(y_true: np.ndarray, pred_log: np.ndarray) -> float:
    return float(np.sqrt(np.mean((np.log1p(y_true) - np.clip(pred_log, 0, None)) ** 2)))


def _tune(
    candidate: Any,
    X: pd.DataFrame,
    y: np.ndarray,
    dates: pd.Series,
    horizon_days: int,
    folds_n: int,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    folds = expanding_folds(dates, horizon_days, n_folds=folds_n)
    trials: list[dict[str, Any]] = []
    for params in candidate.param_grid:
        scores = []
        for tr, va in folds:
            model = clone(candidate.pipeline).set_params(**params)
            model.fit(X.iloc[tr], _log(y[tr]))
            scores.append(_rmsle(y[va], model.predict(X.iloc[va])))
        trials.append(
            {
                "params": params,
                "cv_rmsle": float(np.mean(scores)) if scores else None,
                "folds": len(scores),
            }
        )
    scored = [t for t in trials if t["cv_rmsle"] is not None]
    best = min(scored, key=lambda t: t["cv_rmsle"]) if scored else trials[0]
    return best["params"], trials


def _select(val_scores: dict[str, float], tolerance: float) -> str:
    best = min(val_scores.values())
    for name in COMPLEXITY_ORDER:  # simplest model within tolerance of the best wins
        if name in val_scores and val_scores[name] <= best * (1 + tolerance):
            return name
    raise RuntimeError("no candidate scored")


def run_horizon(
    df: pd.DataFrame, horizon: str, config: dict[str, Any]
) -> tuple[HorizonResult, dict[str, Any]]:
    """Train/evaluate one horizon in memory. Returns the result and the fitted objects."""
    _, horizon_days = HORIZONS[horizon]
    feats = build_features(df, horizon)
    if len(feats) < config["min_rows_per_horizon"]:
        return HorizonResult(
            horizon,
            "INSUFFICIENT_DATA",
            {
                "rows_with_target": int(len(feats)),
                "required": config["min_rows_per_horizon"],
                "reason": "too few albums with an observed release-aligned target; "
                "no model trained",
            },
        ), {}

    dates = feats["release_date"]
    split = temporal_split(dates, horizon_days, config["train_frac"], config["val_frac"])
    if min(split.val.size, split.test.size) < config["min_eval_rows"] or split.train.size == 0:
        return HorizonResult(
            horizon,
            "INSUFFICIENT_DATA",
            {
                "split": split.describe(dates),
                "required_eval_rows": config["min_eval_rows"],
                "reason": "validation/test periods too small after the temporal split",
            },
        ), {}

    X, y = feats[list(FEATURES)], feats["target"].to_numpy(dtype=float)
    tr, va, te = split.train, split.val, split.test
    candidates = make_candidates(config["seed"], config["grids"])

    experiments: dict[str, Any] = {}
    val_scores: dict[str, float] = {}
    tuned: dict[str, Any] = {}
    baseline = HeuristicBaseline().fit(X.iloc[tr], _log(y[tr]))
    experiments["heuristic_baseline"] = {
        "params": {},
        "validation": regression_metrics(y[va], np.expm1(baseline.predict(X.iloc[va]))),
    }
    for cand in candidates:
        params, trials = _tune(
            cand,
            X.iloc[tr],
            y[tr],
            dates.iloc[tr].reset_index(drop=True),
            horizon_days,
            config["cv_folds"],
        )
        model = clone(cand.pipeline).set_params(**params).fit(X.iloc[tr], _log(y[tr]))
        pred = np.expm1(model.predict(X.iloc[va]))
        tuned[cand.name] = (cand, params)
        val_scores[cand.name] = regression_metrics(y[va], pred)["rmsle"]
        experiments[cand.name] = {
            "params": params,
            "cv_trials": trials,
            "validation": regression_metrics(y[va], pred),
        }
    selected = _select(val_scores, config["occam_tolerance"])

    # One refit on train+val (embargoed relative to the test start), one look at test.
    trval = np.concatenate([tr, va])
    trval = trval[
        (dates.iloc[trval] + pd.Timedelta(days=horizon_days) <= split.test_start).to_numpy()
    ]
    fitted: dict[str, Any] = {}
    test_preds: dict[str, np.ndarray] = {}
    final_baseline = HeuristicBaseline().fit(X.iloc[trval], _log(y[trval]))
    test_preds["heuristic_baseline"] = np.expm1(final_baseline.predict(X.iloc[te]))
    for name in {selected, "ridge"} & set(tuned):
        cand, params = tuned[name]
        fitted[name] = clone(cand.pipeline).set_params(**params).fit(X.iloc[trval], _log(y[trval]))
        test_preds[name] = np.expm1(fitted[name].predict(X.iloc[te]))
    for name, pred in test_preds.items():
        experiments.setdefault(name, {})["test"] = regression_metrics(y[te], pred)

    sel_test = experiments[selected]["test"]
    gate: dict[str, bool | None] = {
        "beats_heuristic_baseline": None,
        "beats_linear_baseline": None,
    }
    h = experiments["heuristic_baseline"]["test"]
    gate["beats_heuristic_baseline"] = bool(
        sel_test["rmsle"] < h["rmsle"] and (sel_test["mdape"] or 0) < (h["mdape"] or 0)
    )
    if selected == "ridge":
        gate["beats_linear_baseline"] = None  # the selected model IS the linear baseline
    elif "ridge" in experiments and "test" in experiments["ridge"]:
        r = experiments["ridge"]["test"]
        gate["beats_linear_baseline"] = bool(
            sel_test["rmsle"] < r["rmsle"] and (sel_test["mdape"] or 0) < (r["mdape"] or 0)
        )
    gate["feature_cutoff_enforced"] = True  # by construction in features.build_features
    gate["eligible_for_phase4_review"] = bool(
        gate["beats_heuristic_baseline"] and gate["beats_linear_baseline"] is not False
    )

    val_pred_selected = np.expm1(
        clone(tuned[selected][0].pipeline)
        .set_params(**tuned[selected][1])
        .fit(X.iloc[tr], _log(y[tr]))
        .predict(X.iloc[va])
    )
    detail = {
        "rows_with_target": int(len(feats)),
        "split": split.describe(dates),
        "selected_model": selected,
        "selection_rule": "lowest validation RMSLE; simplest model within "
        f"{config['occam_tolerance']:.0%} of the best",
        "experiments": experiments,
        "test_segments_selected": segment_metrics(feats.iloc[te], test_preds[selected]),
        "residual_quantiles_validation": residual_quantiles(y[va], val_pred_selected),
        "promotion_gate": gate,
    }
    return HorizonResult(horizon, "TRAINED", detail), {"model": fitted[selected], "features": feats}


def run_experiment(
    csv_path: Path,
    df: pd.DataFrame,
    manifest: DatasetManifest,
    horizons: list[str],
    config: dict[str, Any],
    out_dir: Path,
) -> list[HorizonResult]:
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    results: list[HorizonResult] = []
    for horizon in horizons:
        result, objects = run_horizon(df, horizon, config)
        target_dir = out_dir / f"sales_{horizon}" / run_id
        target_dir.mkdir(parents=True, exist_ok=True)
        metadata: dict[str, Any] = {
            "status": "RESEARCH_ONLY",
            "notice": "Offline research artifact. Not validated for production. The Stage 4 "
            "API serves it only if an operator configures its path and the promotion gate passed.",
            "run_id": run_id,
            "model_version": f"research-{run_id}-{horizon}",
            "target_horizon": horizon,
            "target_source": manifest.target_source,
            "target_definition": manifest.target_definition,
            "training_date_utc": datetime.now(UTC).isoformat(),
            "dataset": {
                "name": manifest.name,
                "version": manifest.version,
                "sha256": sha256_file(csv_path),
                "license": manifest.license,
                "license_reference": manifest.license_reference,
            },
            "feature_list": list(FEATURES),
            "feature_schema_version": FEATURE_SCHEMA_VERSION,
            "config": config,
            "library_versions": {
                "python": platform.python_version(),
                "kpop_ml": __version__,
                "scikit-learn": sklearn.__version__,
                "pandas": pd.__version__,
                "numpy": np.__version__,
                "joblib": joblib.__version__,
            },
            "result_status": result.status,
            **result.detail,
        }
        if objects:
            model_path = target_dir / "model.joblib"
            joblib.dump(objects["model"], model_path)
            metadata["artifact_sha256"] = sha256_file(model_path)
            metadata["artifact_contains"] = (
                "sklearn Pipeline (preprocessing + model), predicts log1p(sales)"
            )
        (target_dir / "metadata.json").write_text(
            json.dumps(metadata, indent=2, default=str), encoding="utf-8"
        )
        result.artifact_dir = target_dir
        results.append(result)
    return results
