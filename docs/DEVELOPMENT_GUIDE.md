# Development Guide — K-pop Machine Learning

Dokumen ini menjadi panduan struktur direktori, urutan implementasi bertahap (**Stage 1 → Stage 2**), dan standar pengembangan ketika implementasi disetujui.

> **Status:** Stage 1 dan Stage 2 telah disetujui dan diimplementasikan (Desember 2026). Struktur & perintah aktual ada di §4–§6; §1–§2 dipertahankan sebagai rencana awal.

---

## 1. Proposed Project Structure (`RECOMMENDED`)

Struktur monorepo modular yang memisahkan **Frontend (Next.js)**, **Backend & Data Foundation (FastAPI)**, **ML Research (`DEFERRED` ke Stage 3)**, serta **Infra/Migrations**:

```text
kpop-machine-learning/
├── README.md
├── docs/                               # Dokumentasi produk, arsitektur, data, API, & ML
├── frontend/                           # Aplikasi Next.js (App Router) + TypeScript + Tailwind
│   ├── src/
│   │   ├── app/                        # Halaman: / (Home), /compare, /rankings
│   │   ├── components/                 # UI components (AlbumCard, ComparisonTable, RankingList, States)
│   │   ├── lib/                        # API client wrapper (fetch ke FastAPI), formatters, types
│   │   └── styles/                     # Konfigurasi Tailwind & global CSS
│   ├── package.json
│   └── tsconfig.json
├── backend/                            # Layanan FastAPI + Stage 1 Data Foundation
│   ├── app/
│   │   ├── main.py                     # Inisialisasi FastAPI, CORS, error handlers
│   │   ├── core/                       # Config (.env), logging terstruktur, rate-limit utils
│   │   ├── db/                         # Koneksi PostgreSQL, ORM models, session management
│   │   ├── schemas/                    # Skema Pydantic (request/response & validation)
│   │   ├── integrations/               # Stage 1 API Clients: musicbrainz.py, spotify.py, youtube.py
│   │   ├── ingestion/                  # Orkestrasi extract-validate-normalize-load & retention job
│   │   ├── services/                   # Logika bisnis: catalog, comparison, monthly_ranking
│   │   └── api/v1/                     # Router endpoints (/health, /albums, /compare, /rankings)
│   ├── alembic/                        # Skrip migrasi skema PostgreSQL
│   ├── tests/                          # Unit tests (pytest) & API contract tests
│   └── pyproject.toml
├── ml/                                 # Stage 3 ML Research — pipeline riset offline (lihat §7)
├── data/                               # (Gitignored untuk file besar) raw/ dan processed/
├── models/                             # (Gitignored untuk biner) Stage 4 .joblib + metadata.json
└── infra/                              # docker-compose.yml (PostgreSQL lokal) & .env.example
```

---

## 2. Implementation Sequence — Stage 1 & Stage 2 (`RECOMMENDED`)

Implementasi wajib mengikuti urutan *dependency* antarmodul agar tidak ada komponen UI/API yang dibangun di atas fondasi data yang belum siap:

### Fase A — Stage 1: Data Foundation
1. **Setup Lingkungan & Database Lokal:** Siapkan `infra/` (PostgreSQL lokal via Docker), `.env.example`, dan konfigurasi Alembic untuk entitas Stage 1–2 (`artists`, `albums`, `songs`, `album_videos`, `ingestion_runs`, `external_platform_metrics`, `sales_observations` [Stage 3 ready], `ranking_runs`, `monthly_rankings`).
2. **API Clients & Rate-Limiters:** Bangun adapter terpisah untuk `MusicBrainz` (1 req/detik + `User-Agent`), `Spotify` (*Client Credentials Flow* + token cache), dan `YouTube` (`videos.list` batching).
3. **Validation & Entity Resolution:** Implementasikan skema Pydantic untuk validasi tipe/rentang data serta pencocokan ID lintas platform (`musicbrainz_id`, `spotify_id`, `youtube_video_id` via `album_videos`).
4. **Ingestion Runner & Retention Job:** Bangun CLI/job untuk sinkronisasi data harian, pencatatan `ingestion_runs`, pengelolaan status (`VALID`/`STALE`/`EXPIRED`/`UNAVAILABLE`), serta pembersihan/penyegaran YouTube (`expires_at`).

### Fase B — Stage 2: Core Application
5. **Backend Read & Comparison Services:** Bangun endpoint `GET /api/v1/health`, `GET /api/v1/albums`, `GET /api/v1/albums/{id}`, dan `POST /api/v1/albums/compare` (2–4 album, unik, UUID valid, *missing data = `null`*).
6. **Monthly Ranking Engine:** Bangun layanan `ranking_runs` dan `GET /api/v1/rankings/monthly` (50% Spotify / 50% YouTube, *Percentile Rank*, *Complete Data Default* + *Partial Ranking* terpisah, YouTube $\Delta$ views antar-snapshot) setelah detail `PENDING` (tie-handling, cohort min, Spotify scoring) disetujui.
7. **Frontend Scaffolding & Shared UI:** Siapkan Next.js + TypeScript + Tailwind, *API client* terketik, serta komponen *loading/empty/error states* dan *source badge*.
8. **Halaman Utama, Album Comparison, & Top Albums This Month:** Hubungkan halaman frontend ke endpoint Stage 2 (termasuk *shareable URL query* pada `/compare` yang memanggil `POST /api/v1/albums/compare`).

---

## 3. Standar Kualitas Kode & Keamanan (`CONFIRMED` / `RECOMMENDED`)

- **Python 3.11+:** `ruff` (lint/format), `mypy` (type-check), dan `pytest` (unit + integration test).
- **TypeScript:** `strict: true`, ESLint, dan Prettier.
- **Larangan Commit Secrets & Data Terbatas:** `.env`, `SPOTIFY_CLIENT_SECRET`, `YOUTUBE_API_KEY`, dan dataset pihak ketiga non-open-source dilarang keras masuk ke Git.

---

## 4. Struktur Aktual

```text
kpop-machine-learning/
├── .env.example                  # template env lokal — TIDAK ikut repo (di-gitignore oleh pemilik repo)
├── config/watchlist.example.txt  # contoh watchlist MBID (watchlist.txt di-gitignore)
├── infra/
│   ├── docker-compose.yml        # PostgreSQL 16 lokal (host port 5433)
│   └── postgres/init/            # membuat database kpop_test
├── backend/
│   ├── alembic/versions/0001_initial_schema_stage_1.py
│   ├── app/
│   │   ├── main.py               # create_app: CORS, request-id, rate limit, error handlers
│   │   ├── cli.py                # `kpop` CLI
│   │   ├── core/                 # config, logging, errors, rate_limit
│   │   ├── db/                   # enums, models (9 entitas), session
│   │   ├── schemas/              # api.py + external/{musicbrainz,spotify,youtube}.py
│   │   ├── integrations/         # http.py (retry), musicbrainz.py, spotify.py, youtube.py (DISABLED)
│   │   ├── ingestion/            # normalize, resolution, runs, *_pipeline, retention
│   │   ├── services/             # catalog, ranking_engine, ranking
│   │   ├── jobs/runner.py        # registry + gating + advisory lock
│   │   └── api/v1/               # health, albums (+compare), rankings
│   └── tests/{unit,integration}/
└── frontend/
    └── src/
        ├── app/                  # /, /compare, /rankings, not-found, error
        ├── components/           # ui.tsx, site-header, system-status, compare/*, rankings/*
        ├── lib/                  # api.ts, types.ts, compare-selection.ts, format.ts, use-api.ts
        └── test/                 # setup + fixtures sintetis
```

## 5. Menjalankan Secara Lokal

```bash
# 1) Database
docker compose -f infra/docker-compose.yml up -d      # PostgreSQL di localhost:5433
# Buat .env di root repo. Template .env.example tidak ikut repo (pilihan pemilik repo);
# daftar variabel lengkap ada di docs/DEPLOYMENT.md §3.1. Semua variabel opsional untuk
# menjalankan aplikasi lokal; MUSICBRAINZ_USER_AGENT dibutuhkan untuk ingestion.

# 2) Backend
cd backend
python -m venv .venv && .venv/Scripts/pip install -e ".[dev]"   # Linux/macOS: .venv/bin/...
.venv/Scripts/alembic upgrade head
.venv/Scripts/uvicorn app.main:app --reload --port 8000           # OpenAPI: http://localhost:8000/docs

# 3) Frontend
cd ../frontend
cp .env.local.example .env.local
npm install
npm run dev                                                       # http://localhost:3000
```

### Perintah operator (`kpop`)
| Perintah | Fungsi |
| :--- | :--- |
| `kpop db-check` | Cek koneksi database |
| `kpop ingest musicbrainz --artist-mbid <MBID> [--from-watchlist]` | Ingest artis + *release group* (butuh `MUSICBRAINZ_USER_AGENT`) |
| `kpop ingest spotify-snapshot [--album-id <UUID>]` | Snapshot Spotify untuk album yang sudah dipetakan |
| `kpop link-spotify album|artist <UUID> <SPOTIFY_ID>` | Pemetaan manual ID Spotify yang sudah diverifikasi operator |
| `kpop jobs list` / `kpop jobs run <job> [--dry-run]` | Daftar & eksekusi job terjadwal |

## 6. Testing & Kualitas

```bash
cd backend
.venv/Scripts/pytest            # unit + integration (butuh DB kpop_test; aman: schema di-reset)
.venv/Scripts/ruff check app tests && .venv/Scripts/mypy app

cd ../frontend
npm test && npm run typecheck && npm run lint && npm run build
```

- Test backend memakai `TEST_DATABASE_URL` (default `.../kpop_test`) dan menolak berjalan pada database yang namanya tidak mengandung `kpop_test`.
- Semua API eksternal di-*mock* (`httpx.MockTransport`; `fetch` di-*stub* pada frontend). Tidak ada test yang memanggil API produksi.
- Keterbatasan: tidak ada test browser nyata (Playwright) — responsivitas diverifikasi lewat struktur kelas/komponen dan build produksi.

## 7. Stage 3 — ML Research (`ml/`)

```text
ml/
├── README.md                      # kontrak dataset + perintah
├── pyproject.toml                 # paket kpop-ml (terpisah dari backend)
├── configs/
│   ├── experiment.default.json    # seed, split, ambang minimum, grid
│   └── manifest.template.json     # manifest lisensi dataset
├── kpop_ml/                       # dataset, targets, features, splits, models, evaluation, profile, experiment, cli
├── tests/                         # synthetic.py = fixture SINTETIS (hanya untuk test mekanika)
├── data/                          # dataset (di-gitignore)
└── artifacts/                     # model.joblib + metadata.json (di-gitignore)
```

```bash
cd ml
python -m venv .venv && .venv/Scripts/pip install -e ".[dev]"
.venv/Scripts/pytest && .venv/Scripts/ruff check kpop_ml tests && .venv/Scripts/mypy kpop_ml
.venv/Scripts/kpop-ml validate|profile|train --data data/<file>.csv --manifest data/<file>.manifest.json
```

`ml/` memakai virtualenv sendiri dan tidak diimpor oleh backend/frontend. Semua perintah yang membaca data melewati gerbang lisensi (MODEL_TRAINING §6).
