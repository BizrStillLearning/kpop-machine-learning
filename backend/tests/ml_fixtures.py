"""SYNTHETIC TEST FIXTURE — NOT A REAL MODEL.

Trains throwaway models on randomly generated albums with the real Phase 3 pipeline
(``kpop_ml.experiment.run_experiment``) only to exercise the Stage 4 serving path: artifact
loading, feature construction, response shapes and error handling. The numbers these models
produce are meaningless and must never be reported or served outside tests.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

FAST_CONFIG = {
    "cv_folds": 2,
    "min_rows_per_horizon": 100,
    "min_eval_rows": 10,
    "grids": {
        "ridge": {"alpha": [1.0]},
        "random_forest": {"min_samples_leaf": [5], "max_features": [0.5]},
        "hist_gradient_boosting": {
            "learning_rate": [0.1],
            "max_leaf_nodes": [15],
            "min_samples_leaf": [10],
        },
    },
}


def _synthetic_frame(n_artists: int = 60, seed: int = 3):  # type: ignore[no-untyped-def]
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(seed)
    rows = []
    start = pd.Timestamp("2018-01-01")
    for a in range(n_artists):
        level = rng.normal(9.5, 1.5)
        debut = start + pd.Timedelta(days=int(rng.integers(0, 900)))
        when = debut
        for k in range(int(rng.integers(3, 9))):
            when = when + pd.Timedelta(days=int(rng.integers(60, 240)))
            album_type = str(rng.choice(["mini", "full", "single"], p=[0.6, 0.2, 0.2]))
            s7 = int(np.expm1(level + 0.08 * k + rng.normal(0, 0.3)))
            rows.append(
                {
                    "album_key": f"syn-{a:03d}-{k}",
                    "artist_key": f"syn-artist-{a:03d}",
                    "release_date": when.strftime("%Y-%m-%d"),
                    "album_type": album_type,
                    "track_count": int(rng.integers(1, 13)),
                    "artist_type": str(rng.choice(["group", "soloist"])),
                    "artist_debut_date": debut.strftime("%Y-%m-%d"),
                    "sales_7d": s7,
                    "sales_30d": int(s7 * rng.uniform(1.1, 1.8)),
                }
            )
    return pd.DataFrame(rows)


def make_synthetic_artifacts(tmp: Path) -> dict[str, Path]:
    """Return {horizon: artifact_dir} for 7d and 30d, trained on synthetic data."""
    pytest.importorskip("kpop_ml")
    from kpop_ml.dataset import load_dataset
    from kpop_ml.experiment import load_config, run_experiment

    csv = tmp / "synthetic.csv"
    _synthetic_frame().to_csv(csv, index=False)
    manifest = tmp / "synthetic.manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "name": "synthetic-backend-fixture",
                "version": "0",
                "target_source": "hanteo",
                "target_definition": "SYNTHETIC: first 7/30 days after release",
                "license": "SYNTHETIC-TEST-FIXTURE",
                "license_reference": "backend/tests/ml_fixtures.py",
                "approved_for_research": True,
                "approved_by": "pytest",
                "sha256": hashlib.sha256(csv.read_bytes()).hexdigest(),
                "collected_at": "2026-12-09",
                "notes": "synthetic test fixture, not real data",
            }
        ),
        encoding="utf-8",
    )
    df, m, _ = load_dataset(csv, manifest)
    config = load_config(None)
    config.update(FAST_CONFIG)
    results = run_experiment(csv, df, m, ["7d", "30d"], config, tmp / "artifacts")
    dirs = {r.horizon: r.artifact_dir for r in results if r.artifact_dir is not None}
    for path in dirs.values():
        # TEST OVERRIDE so the success path can be exercised; never done for real artifacts.
        set_gate(path, eligible=True)
    return dirs


def set_gate(path: Path, *, eligible: bool) -> None:
    meta_path = path / "metadata.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["promotion_gate"]["eligible_for_phase4_review"] = eligible
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
