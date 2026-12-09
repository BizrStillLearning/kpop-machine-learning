"""Stage 4 inference helpers, verified on the SYNTHETIC fixture only (mechanics, not results)."""

import json

import numpy as np
import pandas as pd
import pytest

from kpop_ml.dataset import load_dataset
from kpop_ml.experiment import load_config, run_experiment
from kpop_ml.features import FEATURES, build_features, build_inference_features
from kpop_ml.inference import (
    ArtifactError,
    InferenceInputError,
    load_artifact,
    predict,
    prepare_features,
)

from .synthetic import make_synthetic_albums, write_dataset
from .test_models_and_experiment import FAST


@pytest.fixture(scope="module")
def artifacts(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("inference")
    csv, manifest = write_dataset(tmp, make_synthetic_albums(70, seed=1))
    df, m, _ = load_dataset(csv, manifest)
    cfg = load_config(None)
    cfg.update(FAST)
    results = run_experiment(csv, df, m, ["7d", "30d"], cfg, tmp / "out")
    dirs = {r.horizon: r.artifact_dir for r in results}
    for path in dirs.values():
        # TEST OVERRIDE: the synthetic run may or may not pass the gate; force it so the loader's
        # success path can be exercised. Never done for real artifacts.
        _patch(path, lambda meta: meta["promotion_gate"].update(eligible_for_phase4_review=True))
    return df, dirs


def _patch(path, change):
    meta_path = path / "metadata.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    change(meta)
    meta_path.write_text(json.dumps(meta), encoding="utf-8")


def _copy(src, dst):
    dst.mkdir()
    for name in ("model.joblib", "metadata.json"):
        (dst / name).write_bytes((src / name).read_bytes())
    return dst


def test_inference_row_equals_training_row(artifacts):
    df, _ = artifacts
    train = build_features(df, "30d").set_index("album_key")
    for key in df["album_key"].sample(15, random_state=0):
        if key not in train.index:
            continue
        row = build_inference_features(df, "30d", key).iloc[0]
        expected = train.loc[key]
        for name in FEATURES:
            a, b = row[name], expected[name]
            assert (pd.isna(a) and pd.isna(b)) or a == b, (key, name)


def test_inference_never_uses_the_albums_own_sales(artifacts):
    df, _ = artifacts
    key = df["album_key"].iloc[-1]
    changed = df.copy()
    changed.loc[changed["album_key"] == key, ["sales_7d", "sales_30d"]] = 10**9
    a = build_inference_features(df, "7d", key)
    b = build_inference_features(changed, "7d", key)
    pd.testing.assert_frame_equal(a, b)
    assert "target" not in a.columns


def test_load_and_predict_both_horizons(artifacts):
    df, dirs = artifacts
    artist = df["artist_key"].iloc[0]
    group = df[df["artist_key"] == artist]
    records = group.drop(columns=["sales_7d", "sales_30d"]).to_dict("records")
    obs = [
        {
            "album_key": r.album_key,
            "chart_source": "hanteo",
            "period_start": r.release_date,
            "period_end": r.release_date + pd.Timedelta(days=days - 1),
            "sales_count": int(getattr(r, col)),
        }
        for r in group.itertuples()
        for col, days in (("sales_7d", 7), ("sales_30d", 30))
    ]
    key = group["album_key"].iloc[-1]
    for horizon in ("7d", "30d"):
        loaded = load_artifact(dirs[horizon], horizon)
        prepared = prepare_features(
            records, obs, album_key=key, horizon=horizon, target_source="hanteo"
        )
        expected = build_inference_features(df, horizon, key)
        pd.testing.assert_frame_equal(prepared.row, expected, check_dtype=False)
        result = predict(loaded, prepared)
        assert np.isfinite(result.estimated_sales) and result.estimated_sales >= 0
        assert result.lower is not None and result.upper is not None
        assert result.lower <= result.upper
        assert loaded.model_version.endswith(horizon)
        assert loaded.test_metrics is not None


def test_debut_album_needs_no_sales_history(artifacts):
    _, dirs = artifacts
    records = [
        {
            "album_key": "a1",
            "artist_key": "x",
            "release_date": "2024-05-01",
            "album_type": "mini",
            "track_count": None,
            "artist_type": None,
            "artist_debut_date": None,
        }
    ]
    prepared = prepare_features(records, [], album_key="a1", horizon="7d", target_source="hanteo")
    assert prepared.row.iloc[0]["is_debut"] == 1.0
    assert sorted(prepared.missing_optional_inputs) == [
        "artist_debut_date",
        "artist_type",
        "track_count",
    ]
    values = prepared.feature_values()
    assert values["prev_log_sales"] is None  # unknown stays unknown, never 0
    assert np.isfinite(predict(load_artifact(dirs["7d"], "7d"), prepared).estimated_sales)


def _two_albums():
    base = {"artist_key": "x", "track_count": 5, "artist_type": "group", "artist_debut_date": None}
    return [
        {**base, "album_key": "old", "release_date": "2024-01-01", "album_type": "mini"},
        {**base, "album_key": "new", "release_date": "2024-06-01", "album_type": "full"},
    ]


def test_comeback_without_sales_history_is_explicit():
    with pytest.raises(InferenceInputError) as exc:
        prepare_features(_two_albums(), [], album_key="new", horizon="7d", target_source="hanteo")
    assert exc.value.code == "SALES_HISTORY_MISSING"
    # observations from another source never stand in for the model's source
    circle = [
        {
            "album_key": "old",
            "chart_source": "circle",
            "period_start": "2024-01-01",
            "period_end": "2024-01-07",
            "sales_count": 1000,
        }
    ]
    with pytest.raises(InferenceInputError):
        prepare_features(
            _two_albums(), circle, album_key="new", horizon="7d", target_source="hanteo"
        )


def test_calendar_windows_are_not_used_as_history():
    month = [
        {
            "album_key": "old",
            "chart_source": "hanteo",
            "period_start": "2024-01-01",
            "period_end": "2024-01-31",  # calendar month, not release-aligned 30 days
            "sales_count": 5000,
        }
    ]
    prepared = prepare_features(
        _two_albums(), month, album_key="new", horizon="30d", target_source="hanteo"
    )
    assert prepared.priors_with_sales_data == 1
    assert prepared.row.iloc[0]["n_eligible_priors"] == 0.0
    assert np.isnan(prepared.row.iloc[0]["prev_log_sales"])


def test_required_inputs():
    albums = _two_albums()
    albums[1]["release_date"] = None
    with pytest.raises(InferenceInputError) as exc:
        prepare_features(albums, [], album_key="new", horizon="7d", target_source="hanteo")
    assert exc.value.code == "RELEASE_DATE_MISSING"
    albums = _two_albums()
    albums[1]["album_type"] = None
    with pytest.raises(InferenceInputError) as exc:
        prepare_features(albums, [], album_key="new", horizon="7d", target_source="hanteo")
    assert exc.value.code == "ALBUM_TYPE_MISSING"


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (
            lambda m: m["promotion_gate"].update(eligible_for_phase4_review=False),
            "PROMOTION_GATE_NOT_PASSED",
        ),
        (
            lambda m: m["library_versions"].update({"scikit-learn": "0.0.1"}),
            "LIBRARY_VERSION_MISMATCH",
        ),
        (lambda m: m.update(feature_schema_version=999), "FEATURE_SCHEMA_MISMATCH"),
        (lambda m: m.update(feature_list=["track_count"]), "FEATURE_SCHEMA_MISMATCH"),
        (lambda m: m.update(target_horizon="30d"), "HORIZON_MISMATCH"),
        (lambda m: m.update(artifact_sha256="0" * 64), "CHECKSUM_MISMATCH"),
        (lambda m: m.pop("model_version"), "METADATA_INVALID"),
        (lambda m: m.update(result_status="INSUFFICIENT_DATA"), "NOT_TRAINED"),
    ],
)
def test_loader_rejects_unsafe_artifacts(artifacts, tmp_path, change, code):
    _, dirs = artifacts
    path = _copy(dirs["7d"], tmp_path / "copy")
    _patch(path, change)
    with pytest.raises(ArtifactError) as exc:
        load_artifact(path, "7d")
    assert exc.value.code == code


def test_loader_missing_or_corrupt_files(artifacts, tmp_path):
    _, dirs = artifacts
    with pytest.raises(ArtifactError) as exc:
        load_artifact(tmp_path / "nope", "7d")
    assert exc.value.code == "ARTIFACT_NOT_FOUND"

    no_model = _copy(dirs["7d"], tmp_path / "no_model")
    (no_model / "model.joblib").unlink()
    with pytest.raises(ArtifactError) as exc:
        load_artifact(no_model, "7d")
    assert exc.value.code == "ARTIFACT_NOT_FOUND"

    bad_json = _copy(dirs["7d"], tmp_path / "bad_json")
    (bad_json / "metadata.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ArtifactError) as exc:
        load_artifact(bad_json, "7d")
    assert exc.value.code == "METADATA_INVALID"

    tampered = _copy(dirs["7d"], tmp_path / "tampered")
    (tampered / "model.joblib").write_bytes(b"garbage")
    with pytest.raises(ArtifactError) as exc:
        load_artifact(tampered, "7d")
    assert exc.value.code == "CHECKSUM_MISMATCH"


def test_untrained_run_directory_is_refused(tmp_path):
    path = tmp_path / "run"
    path.mkdir()
    (path / "metadata.json").write_text(
        json.dumps({"result_status": "INSUFFICIENT_DATA", "target_horizon": "7d"}),
        encoding="utf-8",
    )
    with pytest.raises(ArtifactError) as exc:
        load_artifact(path, "7d")
    assert exc.value.code == "NOT_TRAINED"
