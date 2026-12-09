"""Temporal splits with an embargo (no random split).

Albums released on the same day always land in the same split. Training rows are embargoed
when their target window would only be complete after the first evaluation date: a model
trained "as of" the start of the validation period could not have known those targets.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class TemporalSplit:
    train: np.ndarray  # positional indices
    val: np.ndarray
    test: np.ndarray
    val_start: pd.Timestamp
    test_start: pd.Timestamp
    embargoed_train: int
    embargoed_val: int

    def describe(self, dates: pd.Series) -> dict[str, object]:
        def span(idx: np.ndarray) -> dict[str, object]:
            if idx.size == 0:
                return {"rows": 0}
            d = dates.iloc[idx]
            return {"rows": int(idx.size), "from": str(d.min().date()), "to": str(d.max().date())}

        return {
            "train": span(self.train),
            "validation": span(self.val),
            "test": span(self.test),
            "embargoed_rows": {"train": self.embargoed_train, "validation": self.embargoed_val},
        }


def _date_cutoff(dates: pd.Series, fraction: float) -> pd.Timestamp:
    """First date such that rows strictly before it make up >= ``fraction`` of all rows."""
    counts = dates.value_counts().sort_index()
    share = (counts.cumsum() / counts.sum()).to_numpy()
    position = int(np.argmax(share >= fraction))
    if position + 1 >= len(counts):
        raise ValueError("not enough distinct release dates for the requested split")
    cutoff: pd.Timestamp = counts.index[position + 1]
    return cutoff


def _embargo(idx: np.ndarray, dates: pd.Series, cutoff: pd.Timestamp, days: int) -> np.ndarray:
    keep = (dates.iloc[idx] + pd.Timedelta(days=days)) <= cutoff
    return idx[keep.to_numpy()]


def temporal_split(
    dates: pd.Series, horizon_days: int, train_frac: float = 0.70, val_frac: float = 0.15
) -> TemporalSplit:
    if not 0 < train_frac < train_frac + val_frac < 1:
        raise ValueError("fractions must satisfy 0 < train < train+val < 1")
    dates = dates.reset_index(drop=True)
    val_start = _date_cutoff(dates, train_frac)
    test_start = _date_cutoff(dates, train_frac + val_frac)
    if test_start <= val_start:
        raise ValueError("validation period is empty; need more distinct release dates")
    positions = np.arange(len(dates))
    train = positions[(dates < val_start).to_numpy()]
    val = positions[((dates >= val_start) & (dates < test_start)).to_numpy()]
    test = positions[(dates >= test_start).to_numpy()]
    train_kept = _embargo(train, dates, val_start, horizon_days)
    val_kept = _embargo(val, dates, test_start, horizon_days)
    return TemporalSplit(
        train=train_kept,
        val=val_kept,
        test=test,
        val_start=val_start,
        test_start=test_start,
        embargoed_train=int(train.size - train_kept.size),
        embargoed_val=int(val.size - val_kept.size),
    )


def expanding_folds(
    dates: pd.Series, horizon_days: int, n_folds: int = 3, min_train_frac: float = 0.5
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Expanding-window CV inside a training period: train on t < c_k, validate on [c_k, c_k+1)."""
    dates = dates.reset_index(drop=True)
    positions = np.arange(len(dates))
    fractions = np.linspace(min_train_frac, 1.0, n_folds + 1)
    cutoffs: list[pd.Timestamp] = []
    for frac in fractions[:-1]:
        try:
            cutoffs.append(_date_cutoff(dates, float(frac)))
        except ValueError:
            break
    cutoffs.append(dates.max() + pd.Timedelta(days=1))
    folds: list[tuple[np.ndarray, np.ndarray]] = []
    for start, end in zip(cutoffs[:-1], cutoffs[1:], strict=True):
        if end <= start:
            continue
        train = _embargo(positions[(dates < start).to_numpy()], dates, start, horizon_days)
        val = positions[((dates >= start) & (dates < end)).to_numpy()]
        if train.size and val.size:
            folds.append((train, val))
    return folds
