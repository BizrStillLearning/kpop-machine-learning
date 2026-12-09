"""``kpop-ml`` — offline research CLI. Every data-reading command passes the license gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from .dataset import HORIZONS, DatasetGateError, DatasetValidationError, load_dataset
from .experiment import load_config, run_experiment
from .profile import profile_dataset, render_markdown
from .targets import build_targets

DEFAULT_OUT = Path(__file__).resolve().parents[1] / "artifacts"


def _add_data_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--data", type=Path, required=True, help="dataset CSV (see ml/data/README.md)")
    p.add_argument("--manifest", type=Path, required=True, help="provenance/license manifest JSON")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kpop-ml", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    _add_data_args(sub.add_parser("validate", help="license gate + data contract check"))
    p_prof = sub.add_parser("profile", help="EDA / data-quality report")
    _add_data_args(p_prof)
    p_prof.add_argument("--out", type=Path, default=DEFAULT_OUT / "eda")

    p_train = sub.add_parser("train", help="run the experiment for one or both horizons")
    _add_data_args(p_train)
    p_train.add_argument("--horizon", choices=[*HORIZONS, "all"], default="all")
    p_train.add_argument("--config", type=Path, default=None)
    p_train.add_argument("--out", type=Path, default=DEFAULT_OUT)

    p_tg = sub.add_parser("build-targets", help="derive release-aligned targets from observations")
    p_tg.add_argument("--albums", type=Path, required=True)
    p_tg.add_argument("--observations", type=Path, required=True)
    p_tg.add_argument("--source", choices=["hanteo", "circle"], required=True)
    p_tg.add_argument("--out", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "build-targets":
            albums = pd.read_csv(args.albums, dtype="string")
            albums["release_date"] = pd.to_datetime(albums["release_date"], format="%Y-%m-%d")
            out, rep = build_targets(
                albums, pd.read_csv(args.observations, dtype="string"), args.source
            )
            out["release_date"] = out["release_date"].dt.strftime("%Y-%m-%d")
            out.to_csv(args.out, index=False)
            print(json.dumps(rep.__dict__, indent=2))
            return 0

        df, manifest, report = load_dataset(args.data, args.manifest)
        for warning in report.warnings:
            print(f"warning: {warning}", file=sys.stderr)
        if args.command == "validate":
            print(
                json.dumps(
                    {
                        "dataset": manifest.name,
                        "version": manifest.version,
                        "rows": report.rows,
                        "status": "OK",
                    },
                    indent=2,
                )
            )
        elif args.command == "profile":
            prof = profile_dataset(df)
            args.out.mkdir(parents=True, exist_ok=True)
            stem = f"{manifest.name}-{manifest.version}"
            (args.out / f"{stem}.json").write_text(json.dumps(prof, indent=2), encoding="utf-8")
            (args.out / f"{stem}.md").write_text(render_markdown(prof, stem), encoding="utf-8")
            print(f"EDA written to {args.out}")
        else:
            horizons = list(HORIZONS) if args.horizon == "all" else [args.horizon]
            for res in run_experiment(
                args.data, df, manifest, horizons, load_config(args.config), args.out
            ):
                selected = res.detail.get("selected_model", "-")
                print(f"{res.horizon}: {res.status} selected={selected} -> {res.artifact_dir}")
    except (DatasetGateError, DatasetValidationError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
