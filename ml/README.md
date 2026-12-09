# ml — Stage 3 ML research (offline, research only)

Put datasets in `ml/data/` (**ignored by Git**). The manifest template is
`ml/configs/manifest.template.json`. No sales dataset is shipped with the repository:
as of December 2026 no candidate passed the license audit (see `docs/DATA_DOCUMENTATION.md` §7).

## Dataset contract (CSV, UTF-8, header row)

| Column | Required | Rule |
| :--- | :--- | :--- |
| `album_key` | yes | unique id (e.g. MusicBrainz release-group MBID) |
| `artist_key` | yes | stable artist id (e.g. MusicBrainz artist MBID) |
| `release_date` | yes | full `YYYY-MM-DD` (T0); partial dates are rejected |
| `album_type` | yes | `full` / `mini` / `single` / `other` |
| `track_count` | no | integer ≥ 1 |
| `artist_type` | no | free category (e.g. `group`, `soloist`) |
| `artist_debut_date` | no | `YYYY-MM-DD`, not after `release_date` |
| `sales_7d` | no* | integer ≥ 0 — physical sales on days 1–7 after release, one source |
| `sales_30d` | no* | integer ≥ 0 — physical sales on days 1–30 after release, same source |

\* Empty = unknown (kept as missing, never 0). Calendar-week/month totals are **not** valid
targets; `kpop-ml build-targets` only accepts exactly release-aligned windows.

## Manifest (license gate)

Copy `configs/manifest.template.json`, fill it in, and set `approved_for_research: true` and
`approved_by` **only after the project owner has approved the source and license**.
`kpop-ml` refuses datasets whose license is empty/unknown, that lack a license reference or
approval, or whose CSV hash differs from the manifest.

## Commands

```bash
cd ml
python -m venv .venv && .venv/Scripts/pip install -e ".[dev]"     # Linux/macOS: .venv/bin/...
.venv/Scripts/kpop-ml validate --data data/x.csv --manifest data/x.manifest.json
.venv/Scripts/kpop-ml profile  --data data/x.csv --manifest data/x.manifest.json   # EDA -> artifacts/eda/
.venv/Scripts/kpop-ml train    --data data/x.csv --manifest data/x.manifest.json \
                               --horizon all --config configs/experiment.default.json
.venv/Scripts/kpop-ml build-targets --albums albums.csv --observations obs.csv --source hanteo --out data/x.csv
.venv/Scripts/pytest && .venv/Scripts/ruff check kpop_ml tests && .venv/Scripts/mypy kpop_ml
```

Artifacts go to `ml/artifacts/sales_<7d|30d>/<run_id>/` (`model.joblib` + `metadata.json`), are
ignored by Git, and are always labelled `RESEARCH_ONLY`. Tests use a clearly labelled
**synthetic fixture** (`tests/synthetic.py`) only to verify pipeline mechanics — its numbers are
not research results. Methodology: `docs/MODEL_TRAINING.md` §6.
