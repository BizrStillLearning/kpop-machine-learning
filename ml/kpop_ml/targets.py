"""Build release-aligned targets from chart observations (e.g. an export of ``sales_observations``).

Only observations whose window is *exactly* the first N days after release are accepted:
``period_start == release_date`` and ``period_end == release_date + (N - 1) days``.
Calendar-month or calendar-week totals are rejected because they are not release-aligned
(DATA_DOCUMENTATION §1.4: Monthly Sales ≠ First-30-Day Sales). Sources are never mixed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from .dataset import HORIZONS, TARGET_SOURCES

OBSERVATION_COLUMNS = ("album_key", "chart_source", "period_start", "period_end", "sales_count")


@dataclass
class TargetBuildReport:
    accepted: dict[str, int] = field(default_factory=dict)
    rejected_not_release_aligned: int = 0
    rejected_other_source: int = 0
    rejected_unknown_album: int = 0
    conflicts: list[str] = field(default_factory=list)


def build_targets(
    albums: pd.DataFrame, observations: pd.DataFrame, source: str
) -> tuple[pd.DataFrame, TargetBuildReport]:
    """Return ``albums`` with ``sales_7d``/``sales_30d`` filled from exact-window observations.

    ``albums`` needs ``album_key`` and a datetime ``release_date``. Albums without a matching
    observation keep NaN. Conflicting duplicate observations raise ``ValueError``.
    """
    if source not in TARGET_SOURCES:
        raise ValueError(f"source must be one of {sorted(TARGET_SOURCES)}")
    missing = [c for c in OBSERVATION_COLUMNS if c not in observations.columns]
    if missing:
        raise ValueError(f"observations missing column(s): {missing}")

    report = TargetBuildReport()
    obs = observations.copy()
    obs["chart_source"] = obs["chart_source"].astype("string").str.strip().str.lower()
    other = obs["chart_source"] != source
    report.rejected_other_source = int(other.sum())
    obs = obs[~other]

    release = albums.set_index("album_key")["release_date"]
    known = obs["album_key"].isin(release.index)
    report.rejected_unknown_album = int((~known).sum())
    obs = obs[known].copy()
    obs["period_start"] = pd.to_datetime(obs["period_start"])
    obs["period_end"] = pd.to_datetime(obs["period_end"])
    obs["sales_count"] = pd.to_numeric(obs["sales_count"])
    obs["release_date"] = obs["album_key"].map(release)

    out = albums.copy()
    used = pd.Series(False, index=obs.index)
    for horizon, (column, days) in HORIZONS.items():
        aligned = (obs["period_start"] == obs["release_date"]) & (
            obs["period_end"] == obs["release_date"] + pd.Timedelta(days=days - 1)
        )
        used |= aligned
        matched = obs[aligned]
        conflicting = matched.groupby("album_key")["sales_count"].nunique()
        conflicting = conflicting[conflicting > 1]
        if not conflicting.empty:
            raise ValueError(
                f"conflicting {horizon} observations for album(s): {sorted(conflicting.index)}"
            )
        values = matched.drop_duplicates("album_key").set_index("album_key")["sales_count"]
        out[column] = out["album_key"].map(values).astype(float)
        report.accepted[horizon] = int(values.size)
    report.rejected_not_release_aligned = int((~used).sum())
    return out, report
