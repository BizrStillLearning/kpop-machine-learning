import json
import math

import pandas as pd
import pytest

from kpop_ml.dataset import DatasetGateError, DatasetValidationError, load_dataset, validate_frame
from kpop_ml.targets import build_targets

from .synthetic import make_synthetic_albums, write_dataset


@pytest.mark.parametrize(
    "override, message",
    [
        ({"approved_for_research": False}, "approved_for_research"),
        ({"license": "Unknown"}, "license is missing or unknown"),
        ({"license_reference": " "}, "license_reference"),
        ({"approved_by": ""}, "approved_by"),
        ({"target_source": "mixed"}, "target_source"),
    ],
)
def test_gate_refuses_uncleared_datasets(tmp_path, override, message):
    csv, manifest = write_dataset(tmp_path, make_synthetic_albums(3), **override)
    with pytest.raises(DatasetGateError, match=message):
        load_dataset(csv, manifest)


def test_gate_detects_file_changed_after_approval(tmp_path):
    csv, manifest = write_dataset(tmp_path, make_synthetic_albums(3))
    csv.write_text(csv.read_text() + "syn-x,syn-y,2020-01-01,mini,,,,1,\n")
    with pytest.raises(DatasetGateError, match="sha256"):
        load_dataset(csv, manifest)


def test_manifest_rejects_unknown_fields(tmp_path):
    csv, manifest = write_dataset(tmp_path, make_synthetic_albums(3))
    data = json.loads(manifest.read_text())
    data["approved_for_training_everything"] = True
    manifest.write_text(json.dumps(data))
    with pytest.raises(DatasetGateError, match="unknown fields"):
        load_dataset(csv, manifest)


def test_valid_dataset_loads_and_missing_stays_nan(tmp_path):
    frame = make_synthetic_albums(3)
    frame.loc[0, "sales_30d"] = None
    frame.loc[1, "track_count"] = None
    csv, manifest = write_dataset(tmp_path, frame)
    df, m, report = load_dataset(csv, manifest)
    assert m.target_source == "hanteo" and report.rows == len(frame)
    row = df.set_index("album_key").loc[frame.loc[0, "album_key"]]
    assert math.isnan(row["sales_30d"])  # never converted to 0
    assert df["track_count"].isna().sum() == 1


def _raw(**cols):
    base = {
        "album_key": ["a1", "a2"],
        "artist_key": ["x", "x"],
        "release_date": ["2024-01-05", "2024-03-01"],
        "album_type": ["mini", "full"],
    }
    base.update(cols)
    return pd.DataFrame(base, dtype="string")


@pytest.mark.parametrize(
    "cols, message",
    [
        ({"album_key": ["a1", "a1"]}, "duplicate"),
        ({"release_date": ["2024-01", "2024-03-01"]}, "full YYYY-MM-DD"),
        ({"album_type": ["mini", "repackage"]}, "album_type"),
        ({"sales_7d": ["-5", "10"]}, "below 0"),
        ({"sales_7d": ["1.5", "10"]}, "non-integer"),
        ({"artist_debut_date": ["2025-01-01", None]}, "after release_date"),
    ],
)
def test_contract_violations(cols, message):
    with pytest.raises(DatasetValidationError, match=message):
        validate_frame(_raw(**cols))


def test_validation_warns_on_inconsistent_horizons():
    _, report = validate_frame(_raw(sales_7d=["100", "10"], sales_30d=["50", "20"]))
    assert any("sales_30d < sales_7d" in w for w in report.warnings)


def test_build_targets_accepts_only_release_aligned_windows():
    albums = pd.DataFrame(
        {
            "album_key": ["a", "b", "c"],
            "release_date": pd.to_datetime(["2024-03-11", "2024-03-25", "2024-04-01"]),
        }
    )
    obs = pd.DataFrame(
        {
            "album_key": ["a", "a", "b", "c", "c", "zz"],
            "chart_source": ["hanteo", "hanteo", "hanteo", "hanteo", "circle", "hanteo"],
            "period_start": [
                "2024-03-11",
                "2024-03-11",
                "2024-03-01",
                "2024-04-01",
                "2024-04-01",
                "2024-04-01",
            ],
            "period_end": [
                "2024-03-17",
                "2024-04-09",
                "2024-03-31",
                "2024-04-07",
                "2024-04-07",
                "2024-04-07",
            ],
            "sales_count": ["1000", "1500", "999", "700", "650", "1"],
        }
    )
    out, rep = build_targets(albums, obs, "hanteo")
    by = out.set_index("album_key")
    assert by.loc["a", "sales_7d"] == 1000 and by.loc["a", "sales_30d"] == 1500
    assert math.isnan(by.loc["b", "sales_7d"])  # calendar month is not "first 30 days"
    assert by.loc["c", "sales_7d"] == 700  # circle row ignored, sources not mixed
    assert rep.rejected_not_release_aligned == 1
    assert rep.rejected_other_source == 1 and rep.rejected_unknown_album == 1


def test_build_targets_rejects_conflicting_duplicates():
    albums = pd.DataFrame({"album_key": ["a"], "release_date": pd.to_datetime(["2024-03-11"])})
    obs = pd.DataFrame(
        {
            "album_key": ["a", "a"],
            "chart_source": ["hanteo"] * 2,
            "period_start": ["2024-03-11"] * 2,
            "period_end": ["2024-03-17"] * 2,
            "sales_count": ["10", "11"],
        }
    )
    with pytest.raises(ValueError, match="conflicting"):
        build_targets(albums, obs, "hanteo")
