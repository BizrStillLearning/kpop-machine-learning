"""SYNTHETIC TEST FIXTURE — NOT REAL DATA.

Randomly generated albums used *only* to verify pipeline mechanics (gating, leakage rules,
splits, determinism, artifact writing). Numbers produced from this data are meaningless and
must never be reported as research results or used to train a model outside these tests.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

SYNTHETIC_LICENSE = "SYNTHETIC-TEST-FIXTURE"


def make_synthetic_albums(n_artists: int = 60, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    start = pd.Timestamp("2018-01-01")
    for a in range(n_artists):
        level = rng.normal(9.5, 1.5)  # artist-level log-sales
        debut = start + pd.Timedelta(days=int(rng.integers(0, 900)))
        date = debut
        for k in range(int(rng.integers(3, 9))):
            date = date + pd.Timedelta(days=int(rng.integers(60, 240)))
            album_type = rng.choice(["mini", "full", "single"], p=[0.6, 0.2, 0.2])
            log7 = level + 0.08 * k + (0.4 if album_type == "full" else 0) + rng.normal(0, 0.3)
            s7 = int(np.expm1(log7))
            rows.append(
                {
                    "album_key": f"syn-{a:03d}-{k}",
                    "artist_key": f"syn-artist-{a:03d}",
                    "release_date": date.strftime("%Y-%m-%d"),
                    "album_type": album_type,
                    "track_count": int(rng.integers(1, 13)),
                    "artist_type": rng.choice(["group", "soloist"]),
                    "artist_debut_date": debut.strftime("%Y-%m-%d"),
                    "sales_7d": s7,
                    "sales_30d": int(s7 * rng.uniform(1.1, 1.8)),
                }
            )
    return pd.DataFrame(rows)


def write_dataset(
    tmp: Path, frame: pd.DataFrame, **manifest_overrides: object
) -> tuple[Path, Path]:
    csv = tmp / "dataset.csv"
    frame.to_csv(csv, index=False)
    manifest = {
        "name": "synthetic-fixture",
        "version": "0",
        "target_source": "hanteo",
        "target_definition": "SYNTHETIC: first 7/30 days after release",
        "license": SYNTHETIC_LICENSE,
        "license_reference": "tests/synthetic.py",
        "approved_for_research": True,
        "approved_by": "pytest",
        "sha256": hashlib.sha256(csv.read_bytes()).hexdigest(),
        "collected_at": "2026-12-09",
        "notes": "synthetic test fixture, not real data",
    }
    manifest.update(manifest_overrides)
    path = tmp / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return csv, path
