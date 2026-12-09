import math

import numpy as np
import pandas as pd
import pytest

from kpop_ml.dataset import validate_frame
from kpop_ml.features import FEATURES, build_features
from kpop_ml.splits import expanding_folds, temporal_split

from .synthetic import make_synthetic_albums


def _frame(rows):
    raw = pd.DataFrame(
        rows,
        columns=["album_key", "artist_key", "release_date", "album_type", "sales_7d", "sales_30d"],
    ).astype("string")
    df, _ = validate_frame(raw)
    return df


def test_prior_sales_only_from_completed_windows():
    df = _frame(
        [
            ("p1", "x", "2024-01-01", "mini", "1000", "3000"),
            ("p2", "x", "2024-01-11", "mini", "2000", "5000"),  # 10 days after p1
        ]
    )
    f7 = build_features(df, "7d").set_index("album_key")
    f30 = build_features(df, "30d").set_index("album_key")
    # p1's 7-day total was complete on 2024-01-08 (< T0) -> usable for 7d
    assert f7.loc["p2", "prev_log_sales"] == pytest.approx(math.log1p(1000))
    # p1's 30-day total was not known yet on 2024-01-11 -> must be missing for 30d
    assert math.isnan(f30.loc["p2", "prev_log_sales"])
    assert f30.loc["p2", "n_prior_releases"] == 1 and f30.loc["p2", "n_eligible_priors"] == 0
    assert f7.loc["p1", "is_debut"] == 1.0 and f7.loc["p2", "is_debut"] == 0.0


def test_same_day_releases_do_not_see_each_other():
    df = _frame(
        [
            ("s1", "x", "2024-05-01", "mini", "10", "20"),
            ("s2", "x", "2024-05-01", "single", "30", "40"),
        ]
    )
    f = build_features(df, "7d")
    assert (f["n_prior_releases"] == 0).all()


def test_features_do_not_depend_on_future_rows():
    """Leakage property: changing anything released on/after T0 never changes features at T0."""
    frame = make_synthetic_albums(25, seed=3)
    df, _ = validate_frame(frame.astype("string"))
    cutoff = df["release_date"].quantile(0.6)
    base = build_features(df, "30d")
    mutated = df.copy()
    future = mutated["release_date"] >= cutoff
    mutated.loc[future, ["sales_7d", "sales_30d"]] *= 50
    mutated.loc[future, "track_count"] = 99
    after = build_features(mutated, "30d")
    past_keys = df.loc[~future, "album_key"]
    left = base.set_index("album_key").loc[past_keys.values, list(FEATURES)]
    right = after.set_index("album_key").loc[past_keys.values, list(FEATURES)]
    pd.testing.assert_frame_equal(left, right)


def test_rows_without_target_are_history_but_not_training_rows():
    df = _frame(
        [
            ("h1", "x", "2023-01-01", "mini", "500", ""),
            ("h2", "x", "2024-01-01", "mini", "800", "900"),
        ]
    )
    f30 = build_features(df, "30d")
    assert list(f30["album_key"]) == ["h2"]
    assert f30.iloc[0]["n_prior_releases"] == 1 and math.isnan(f30.iloc[0]["prev_log_sales"])


def test_temporal_split_order_no_shared_dates_and_embargo():
    weekly = list(pd.date_range("2024-01-01", periods=20, freq="7D"))
    dates = pd.Series([weekly[0]] * 3 + weekly + [weekly[-1]] * 2)
    split = temporal_split(dates, horizon_days=30, train_frac=0.5, val_frac=0.25)
    tr, va, te = (dates.iloc[i] for i in (split.train, split.val, split.test))
    assert tr.max() < va.min() and va.max() < te.min()
    assert set(tr) & set(va) == set() and set(va) & set(te) == set()
    # every kept training row has a target window that finished before validation starts
    assert ((tr + pd.Timedelta(days=30)) <= split.val_start).all()
    assert split.embargoed_train >= 1


def test_expanding_folds_are_forward_only():
    dates = pd.Series(pd.date_range("2020-01-01", periods=120, freq="7D"))
    folds = expanding_folds(dates, horizon_days=7, n_folds=3)
    assert len(folds) == 3
    previous = 0
    for train, val in folds:
        assert dates.iloc[train].max() < dates.iloc[val].min()
        assert train.size > previous
        previous = train.size
    assert (
        np.concatenate([v for _, v in folds]).size
        == np.unique(np.concatenate([v for _, v in folds])).size
    )
