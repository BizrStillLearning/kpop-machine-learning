"""Leakage-safe feature engineering (cutoff t <= T0).

For an album released on T0 and horizon h (7 or 30 days):

* Artist history only uses albums of the same artist released **strictly before** T0.
* A prior album's sales for horizon h are only usable if its target window had *finished*
  before T0, i.e. ``prior_release + h days <= T0``. Otherwise that number did not exist yet
  at prediction time (a 30-day total of an album released 20 days earlier is unknown).
* No post-release signal (Spotify/YouTube after T0, chart ranks of the target period) is used.

``is_debut`` / prior-release counts are relative to the albums present in the dataset, so a
dataset that does not cover an artist's full discography will mislabel comebacks as debuts.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .dataset import HORIZONS

NUMERIC_FEATURES = (
    "track_count",
    "career_days",
    "days_since_last_release",
    "n_prior_releases",
    "n_eligible_priors",
    "is_debut",
    "prev_log_sales",
    "artist_mean_log_sales",
    "release_month",
    "release_dayofweek",
)
CATEGORICAL_FEATURES = ("album_type", "artist_type")
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
#: Bump whenever feature names, order or construction change; artifacts record it and the
#: inference loader refuses artifacts built with a different schema.
FEATURE_SCHEMA_VERSION = 1
META_COLUMNS = ("album_key", "artist_key", "release_date")


def _feature_rows(df: pd.DataFrame, horizon: str) -> pd.DataFrame:
    """One feature row per album in ``df`` (target may be NaN). Shared by training and
    inference so both use exactly the same feature construction."""
    target_col, days = HORIZONS[horizon]
    window = pd.Timedelta(days=days)
    rows: list[dict[str, object]] = []

    for _artist, group in df.sort_values(["release_date", "album_key"]).groupby(
        "artist_key", sort=False
    ):
        dates = group["release_date"].to_numpy()
        targets = group[target_col].to_numpy(dtype=float)
        for i, (_, album) in enumerate(group.iterrows()):
            t0 = album["release_date"]
            before = dates < np.datetime64(t0)  # strictly before; same-day releases excluded
            eligible = before & (dates + np.timedelta64(window) <= np.datetime64(t0))
            eligible &= ~np.isnan(targets)
            prior_dates = dates[before]
            elig_targets = targets[eligible]
            elig_dates = dates[eligible]
            debut = album["artist_debut_date"]
            rows.append(
                {
                    "album_key": album["album_key"],
                    "artist_key": album["artist_key"],
                    "release_date": t0,
                    "track_count": album["track_count"],
                    "career_days": float((t0 - debut).days) if pd.notna(debut) else np.nan,
                    "days_since_last_release": (
                        float((t0 - pd.Timestamp(prior_dates.max())).days)
                        if prior_dates.size
                        else np.nan
                    ),
                    "n_prior_releases": float(prior_dates.size),
                    "n_eligible_priors": float(elig_targets.size),
                    "is_debut": float(prior_dates.size == 0),
                    "prev_log_sales": (
                        float(np.log1p(elig_targets[np.argmax(elig_dates)]))
                        if elig_targets.size
                        else np.nan
                    ),
                    "artist_mean_log_sales": (
                        float(np.mean(np.log1p(elig_targets))) if elig_targets.size else np.nan
                    ),
                    "release_month": float(t0.month),
                    "release_dayofweek": float(t0.day_of_week),
                    "album_type": album["album_type"],
                    "artist_type": album["artist_type"],
                    "target": targets[i],
                }
            )

    out = pd.DataFrame(rows, columns=[*META_COLUMNS, *FEATURES, "target"])
    for col in CATEGORICAL_FEATURES:
        out[col] = out[col].astype(object).where(out[col].notna(), np.nan)
    return out


def build_features(df: pd.DataFrame, horizon: str) -> pd.DataFrame:
    """Return one row per album with an observed target for ``horizon``.

    Columns: META_COLUMNS + FEATURES + ``target`` (raw sales count).
    History is computed from *all* albums (including ones without a target for this horizon),
    but only rows whose own target is observed are returned for modelling.
    """
    out = _feature_rows(df, horizon)
    out = out[out["target"].notna()]
    return out.sort_values(["release_date", "album_key"]).reset_index(drop=True)


def build_inference_features(df: pd.DataFrame, horizon: str, album_key: str) -> pd.DataFrame:
    """Feature row (META_COLUMNS + FEATURES) for one album, for prediction at its T0.

    ``df`` follows the dataset contract and holds the album plus its artist's other albums.
    The album's own sales (if any) are never used: history only looks strictly before T0, and
    the ``target`` column is dropped.
    """
    if album_key not in set(df["album_key"]):
        raise KeyError(album_key)
    artist = df.loc[df["album_key"] == album_key, "artist_key"].iloc[0]
    rows = _feature_rows(df[df["artist_key"] == artist], horizon)
    row = rows[rows["album_key"] == album_key]
    return row[[*META_COLUMNS, *FEATURES]].reset_index(drop=True)
