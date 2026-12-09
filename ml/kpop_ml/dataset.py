"""Dataset contract, provenance manifest and the license gate.

A research dataset is a CSV file plus a JSON manifest. The manifest records where the data
comes from, under which license, and whether the project owner approved it for research.
Every command that reads data goes through :func:`load_dataset`, which refuses to continue
unless the manifest passes :func:`check_manifest` and the CSV hash matches the manifest.

Missing values stay missing (NaN); they are never converted to 0.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

HORIZONS: dict[str, tuple[str, int]] = {"7d": ("sales_7d", 7), "30d": ("sales_30d", 30)}
TARGET_SOURCES = frozenset({"hanteo", "circle"})
ALBUM_TYPES = frozenset({"full", "mini", "single", "other"})
REQUIRED_COLUMNS = ("album_key", "artist_key", "release_date", "album_type")
OPTIONAL_COLUMNS = ("track_count", "artist_type", "artist_debut_date", "sales_7d", "sales_30d")
_UNACCEPTABLE_LICENSES = frozenset({"", "unknown", "unspecified", "none", "n/a", "unclear"})


class DatasetGateError(Exception):
    """The dataset may not be used (license/approval/provenance problem)."""


class DatasetValidationError(Exception):
    """The dataset violates the data contract."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


@dataclass(frozen=True)
class DatasetManifest:
    name: str
    version: str
    target_source: str
    target_definition: str
    license: str
    license_reference: str
    approved_for_research: bool
    approved_by: str
    sha256: str
    collected_at: str
    notes: str = ""

    @classmethod
    def from_file(cls, path: Path) -> DatasetManifest:
        raw = json.loads(path.read_text(encoding="utf-8"))
        known = {f for f in cls.__dataclass_fields__}
        unknown = set(raw) - known
        if unknown:
            raise DatasetGateError(f"manifest has unknown fields: {sorted(unknown)}")
        try:
            return cls(**raw)
        except TypeError as exc:  # missing required field
            raise DatasetGateError(f"invalid manifest: {exc}") from exc

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ValidationReport:
    rows: int
    warnings: list[str] = field(default_factory=list)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_manifest(manifest: DatasetManifest) -> None:
    """Raise :class:`DatasetGateError` unless the dataset is cleared for research use."""
    problems: list[str] = []
    if manifest.license.strip().lower() in _UNACCEPTABLE_LICENSES:
        problems.append("license is missing or unknown")
    if not manifest.license_reference.strip():
        problems.append("license_reference is empty (link/agreement id proving the license)")
    if manifest.approved_for_research is not True:
        problems.append("approved_for_research is not true (owner approval required)")
    if not manifest.approved_by.strip():
        problems.append("approved_by is empty")
    if manifest.target_source not in TARGET_SOURCES:
        problems.append(f"target_source must be one of {sorted(TARGET_SOURCES)} (no mixing)")
    if not manifest.target_definition.strip():
        problems.append("target_definition is empty")
    if problems:
        raise DatasetGateError("dataset is not cleared for research: " + "; ".join(problems))


def _parse_dates(series: pd.Series, column: str, errors: list[str], required: bool) -> pd.Series:
    text = series.astype("string").str.strip()
    parsed = pd.to_datetime(text, format="%Y-%m-%d", errors="coerce")
    bad = parsed.isna() & text.notna() & (text != "")
    if bad.any():
        errors.append(f"{column}: {int(bad.sum())} value(s) are not full YYYY-MM-DD dates")
    if required and parsed.isna().any():
        errors.append(f"{column}: {int(parsed.isna().sum())} missing value(s)")
    return parsed


def _parse_counts(series: pd.Series, column: str, errors: list[str], minimum: int) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce")
    bad = numeric.isna() & series.notna() & (series.astype("string").str.strip() != "")
    if bad.any():
        errors.append(f"{column}: {int(bad.sum())} non-numeric value(s)")
    non_integer = numeric.notna() & (numeric != np.floor(numeric))
    if non_integer.any():
        errors.append(f"{column}: {int(non_integer.sum())} non-integer value(s)")
    below = numeric.notna() & (numeric < minimum)
    if below.any():
        errors.append(f"{column}: {int(below.sum())} value(s) below {minimum}")
    return numeric.astype("Float64").astype(float)  # NaN stays NaN


def validate_frame(raw: pd.DataFrame) -> tuple[pd.DataFrame, ValidationReport]:
    """Validate and normalise a raw dataset frame. Raises DatasetValidationError."""
    errors: list[str] = []
    missing = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    if missing:
        raise DatasetValidationError([f"missing required column(s): {missing}"])
    extra = sorted(set(raw.columns) - set(REQUIRED_COLUMNS) - set(OPTIONAL_COLUMNS))

    df = pd.DataFrame(index=raw.index)
    for col in ("album_key", "artist_key"):
        values = raw[col].astype("string").str.strip()
        if values.isna().any() or (values == "").any():
            errors.append(f"{col}: empty value(s)")
        df[col] = values
    if df["album_key"].duplicated().any():
        errors.append(f"album_key: {int(df['album_key'].duplicated().sum())} duplicate(s)")

    df["release_date"] = _parse_dates(raw["release_date"], "release_date", errors, required=True)
    album_type = raw["album_type"].astype("string").str.strip().str.lower()
    bad_type = ~album_type.isin(ALBUM_TYPES)
    if bad_type.any():
        errors.append(f"album_type: {int(bad_type.sum())} value(s) outside {sorted(ALBUM_TYPES)}")
    df["album_type"] = album_type

    def optional(col: str) -> pd.Series:
        return raw[col] if col in raw.columns else pd.Series(pd.NA, index=raw.index)

    df["track_count"] = _parse_counts(optional("track_count"), "track_count", errors, minimum=1)
    artist_type = optional("artist_type").astype("string").str.strip().str.lower()
    df["artist_type"] = artist_type.mask(artist_type == "")
    df["artist_debut_date"] = _parse_dates(
        optional("artist_debut_date"), "artist_debut_date", errors, required=False
    )
    late_debut = df["artist_debut_date"].notna() & (df["artist_debut_date"] > df["release_date"])
    if late_debut.any():
        errors.append(f"artist_debut_date: {int(late_debut.sum())} after release_date")
    for target, _days in HORIZONS.values():
        df[target] = _parse_counts(optional(target), target, errors, minimum=0)

    if errors:
        raise DatasetValidationError(errors)

    report = ValidationReport(rows=len(df))
    if extra:
        report.warnings.append(f"ignored unknown column(s): {extra}")
    no_target = df[[t for t, _ in HORIZONS.values()]].isna().all(axis=1)
    if no_target.any():
        report.warnings.append(f"{int(no_target.sum())} row(s) have no target for any horizon")
    both = df["sales_7d"].notna() & df["sales_30d"].notna()
    inconsistent = both & (df["sales_30d"] < df["sales_7d"])
    if inconsistent.any():
        report.warnings.append(
            f"{int(inconsistent.sum())} row(s) have sales_30d < sales_7d (check source/unit)"
        )
    return df.sort_values(["release_date", "album_key"]).reset_index(drop=True), report


def load_dataset(
    csv_path: Path, manifest_path: Path
) -> tuple[pd.DataFrame, DatasetManifest, ValidationReport]:
    """Gate + hash check + contract validation. The only supported way to read research data."""
    manifest = DatasetManifest.from_file(manifest_path)
    check_manifest(manifest)
    actual = sha256_file(csv_path)
    if actual != manifest.sha256.lower():
        raise DatasetGateError(
            f"CSV sha256 {actual} does not match manifest ({manifest.sha256}); "
            "the file changed after approval — re-review and update the manifest"
        )
    raw = pd.read_csv(csv_path, dtype="string", keep_default_na=True)
    df, report = validate_frame(raw)
    return df, manifest, report
