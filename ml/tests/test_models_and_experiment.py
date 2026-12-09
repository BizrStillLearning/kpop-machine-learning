import json

import joblib
import numpy as np
import pandas as pd
import pytest

from kpop_ml.cli import main
from kpop_ml.dataset import load_dataset
from kpop_ml.evaluation import regression_metrics, residual_quantiles, segment_metrics
from kpop_ml.experiment import _select, load_config, run_experiment, run_horizon
from kpop_ml.models import HeuristicBaseline
from kpop_ml.profile import profile_dataset, render_markdown

from .synthetic import make_synthetic_albums, write_dataset

FAST = {
    "cv_folds": 2,
    "min_rows_per_horizon": 100,
    "min_eval_rows": 10,
    "grids": {
        "ridge": {"alpha": [1.0, 10.0]},
        "random_forest": {"min_samples_leaf": [5], "max_features": [0.5]},
        "hist_gradient_boosting": {
            "learning_rate": [0.1],
            "max_leaf_nodes": [15],
            "min_samples_leaf": [10],
        },
    },
}


def _config(**extra):
    cfg = load_config(None)
    cfg.update(FAST)
    cfg.update(extra)
    return cfg


def test_metrics_on_known_values():
    m = regression_metrics(np.array([100.0, 200.0, 400.0]), np.array([100.0, 100.0, 800.0]))
    assert m["mae"] == pytest.approx(500 / 3)
    assert m["mdape"] == pytest.approx(0.5) and m["mape"] == pytest.approx((0 + 0.5 + 1.0) / 3)
    assert m["rmsle"] > 0 and m["n"] == 3
    assert regression_metrics(np.array([]), np.array([])) == {"n": 0}
    assert residual_quantiles(np.ones(5), np.ones(5)) is None


def test_metrics_clip_negative_predictions():
    m = regression_metrics(np.array([10.0, 20.0]), np.array([-5.0, 20.0]))
    assert m["mae"] == pytest.approx(5.0)


def test_heuristic_baseline_uses_previous_album_then_debut_median():
    X = pd.DataFrame(
        {
            "album_type": ["mini", "mini", "full", "mini"],
            "is_debut": [1.0, 1.0, 1.0, 0.0],
            "prev_log_sales": [np.nan, np.nan, np.nan, 7.0],
        }
    )
    y = np.array([4.0, 6.0, 8.0, 9.0])
    model = HeuristicBaseline().fit(X, y)
    pred = model.predict(
        pd.DataFrame(
            {
                "album_type": ["mini", "full", "single", "mini"],
                "is_debut": [1.0, 1.0, 1.0, 0.0],
                "prev_log_sales": [np.nan, np.nan, np.nan, 3.0],
            }
        )
    )
    assert pred.tolist() == [5.0, 8.0, 6.0, 3.0]  # single -> median of all debuts


def test_occam_selection_prefers_simpler_model_within_tolerance():
    assert (
        _select({"ridge": 0.505, "random_forest": 0.499, "hist_gradient_boosting": 0.49}, 0.02)
        == "random_forest"
    )
    assert (
        _select({"ridge": 0.60, "random_forest": 0.50, "hist_gradient_boosting": 0.49}, 0.02)
        == "hist_gradient_boosting"
    )


def test_insufficient_data_trains_nothing(tmp_path):
    csv, manifest = write_dataset(tmp_path, make_synthetic_albums(5))
    df, m, _ = load_dataset(csv, manifest)
    result, objects = run_horizon(df, "7d", load_config(None))
    assert result.status == "INSUFFICIENT_DATA" and objects == {}
    results = run_experiment(csv, df, m, ["7d"], load_config(None), tmp_path / "out")
    meta = json.loads((results[0].artifact_dir / "metadata.json").read_text())
    assert meta["result_status"] == "INSUFFICIENT_DATA"
    assert not (results[0].artifact_dir / "model.joblib").exists()


@pytest.fixture(scope="module")
def synthetic_run(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("exp")
    csv, manifest = write_dataset(tmp, make_synthetic_albums(70, seed=1))
    df, m, _ = load_dataset(csv, manifest)
    results = run_experiment(csv, df, m, ["7d", "30d"], _config(), tmp / "out")
    return df, results


def test_pipeline_end_to_end_mechanics_on_synthetic_fixture(synthetic_run):
    df, results = synthetic_run
    assert [r.horizon for r in results] == ["7d", "30d"]
    for res in results:
        assert res.status == "TRAINED"
        meta = json.loads((res.artifact_dir / "metadata.json").read_text())
        assert meta["status"] == "RESEARCH_ONLY"
        assert meta["dataset"]["license"] == "SYNTHETIC-TEST-FIXTURE"
        assert {"heuristic_baseline", "ridge"} <= set(meta["experiments"])
        assert "test" in meta["experiments"][meta["selected_model"]]
        assert set(meta["promotion_gate"]) >= {
            "beats_heuristic_baseline",
            "eligible_for_phase4_review",
        }
        split = meta["split"]
        assert (
            split["train"]["to"]
            < split["validation"]["from"]
            <= split["validation"]["to"]
            < split["test"]["from"]
        )
        model = joblib.load(res.artifact_dir / "model.joblib")
        assert hasattr(model, "predict")  # full sklearn pipeline incl. preprocessing


def test_training_is_reproducible(synthetic_run, tmp_path):
    df, results = synthetic_run
    first = json.loads((results[0].artifact_dir / "metadata.json").read_text())
    again, _ = run_horizon(df, "7d", _config())
    assert again.detail["experiments"] == json.loads(json.dumps(first["experiments"]))


def test_segments_and_profile(synthetic_run):
    df, results = synthetic_run
    meta = json.loads((results[0].artifact_dir / "metadata.json").read_text())
    assert set(meta["test_segments_selected"]) == {
        "volume",
        "artist_status",
        "album_type",
        "quarter",
    }
    prof = profile_dataset(df)
    assert prof["rows"] == len(df) and prof["targets"]["7d"]["observed"] == len(df)
    assert "spearman_with_log_target" in prof["targets"]["30d"]
    assert "# EDA" in render_markdown(prof, "synthetic")
    seg = segment_metrics(
        pd.DataFrame(
            {
                "target": [5.0, 50_000.0],
                "is_debut": [1.0, 0.0],
                "album_type": ["mini", "full"],
                "release_date": pd.to_datetime(["2024-01-01", "2024-05-01"]),
            }
        ),
        np.array([5.0, 40_000.0]),
    )
    assert set(seg["volume"]) == {"<10k", "10k-100k"}


def test_cli_refuses_unapproved_dataset(tmp_path, capsys):
    csv, manifest = write_dataset(tmp_path, make_synthetic_albums(3), approved_for_research=False)
    assert (
        main(["train", "--data", str(csv), "--manifest", str(manifest), "--out", str(tmp_path)])
        == 2
    )
    assert "not cleared" in capsys.readouterr().err
    assert not any(tmp_path.glob("sales_*"))


def test_cli_validate_and_profile(tmp_path, capsys):
    csv, manifest = write_dataset(tmp_path, make_synthetic_albums(4))
    assert main(["validate", "--data", str(csv), "--manifest", str(manifest)]) == 0
    assert '"status": "OK"' in capsys.readouterr().out
    assert (
        main(
            [
                "profile",
                "--data",
                str(csv),
                "--manifest",
                str(manifest),
                "--out",
                str(tmp_path / "eda"),
            ]
        )
        == 0
    )
    assert (tmp_path / "eda" / "synthetic-fixture-0.md").exists()


def test_cli_build_targets(tmp_path, capsys):
    (tmp_path / "albums.csv").write_text("album_key,release_date\na,2024-03-11\n")
    (tmp_path / "obs.csv").write_text(
        "album_key,chart_source,period_start,period_end,sales_count\na,hanteo,2024-03-11,2024-03-17,42\n"
    )
    out = tmp_path / "targets.csv"
    assert (
        main(
            [
                "build-targets",
                "--albums",
                str(tmp_path / "albums.csv"),
                "--observations",
                str(tmp_path / "obs.csv"),
                "--source",
                "hanteo",
                "--out",
                str(out),
            ]
        )
        == 0
    )
    assert pd.read_csv(out).loc[0, "sales_7d"] == 42
