# Development Guide — K-pop Machine Learning

Dokumen ini menjadi panduan struktur direktori, urutan implementasi bertahap (**Stage 1 → Stage 2**), dan standar pengembangan ketika implementasi disetujui.

> **Status:** Stage 1–2 diimplementasikan, Stage 3 (pipeline riset `ml/`) dan Stage 4 (integrasi prediksi, §8) selesai secara kode (Desember 2026). Struktur & perintah aktual ada di §4–§8; §1–§2 dipertahankan sebagai rencana awal.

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
│   │   ├── ml/registry.py        # Stage 4: muat & cache artefak model per horizon
│   │   ├── services/             # catalog, ranking_engine, ranking, prediction (Stage 4)
│   │   ├── jobs/runner.py        # registry + gating + advisory lock
│   │   └── api/v1/               # health, albums (+compare), rankings, predictions (Stage 4)
│   └── tests/{unit,integration}/
└── frontend/
    └── src/
        ├── app/                  # /, /compare, /rankings, /predictions, not-found, error
        ├── components/           # ui.tsx, site-header, system-status, compare/*, rankings/*, prediction/*
        ├── lib/                  # api.ts, types.ts, compare-selection.ts, format.ts, prediction.ts, use-api.ts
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
.venv/Scripts/pip install -e ../ml                              # runtime prediksi (Stage 4; opsional)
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
| `kpop ingest catalog [--limit N] [--query Q]` | Impor grup K-pop + member dari MusicBrainz (default: tag `k-pop`, debut ≥ 2012, satu query per tahun) |
| `kpop ingest musicbrainz --from-catalog` | Ingest album semua grup katalog (lama: 1 permintaan/detik, ±2 permintaan per *release group*) |
| `kpop ingest spotify-catalog [--artist-id <UUID>]` | Tautkan artis/album/track katalog ke Spotify (ID & UPC saja) |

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

`ml/` memakai virtualenv sendiri untuk riset. Sejak Stage 4 backend mengimpor **hanya** `kpop_ml.inference` (dan modul fitur/target yang dipakainya) secara *lazy*; frontend tidak pernah mengimpor `ml/`. Semua perintah yang membaca data melewati gerbang lisensi (MODEL_TRAINING §6).

## 8. Stage 4 — ML Integration

**Menjalankan inferensi lokal**
```bash
cd backend
.venv/Scripts/pip install -e ../ml          # kpop_ml 0.4.0 + scikit-learn (versi harus sama dengan saat training)
# Saat model yang lolos gate tersedia (hasil `kpop-ml train`), set di .env:
#   ML_MODEL_7D_PATH=../ml/artifacts/sales_7d/<run_id>
#   ML_MODEL_30D_PATH=../ml/artifacts/sales_30d/<run_id>
.venv/Scripts/uvicorn app.main:app --port 8000
curl http://localhost:8000/api/v1/models/active
curl -X POST http://localhost:8000/api/v1/predictions/sales \
     -H "Content-Type: application/json" -d '{"album_id": "<uuid>"}'
```
Tanpa `ML_MODEL_*` (kondisi saat ini) status `UNAVAILABLE` dan `POST` menghasilkan `503 MODEL_UNAVAILABLE`; halaman `/predictions` menampilkan state "Prediksi penjualan belum tersedia".

**Testing**
- `ml/tests/test_inference.py`: kesetaraan fitur training vs inferensi, penolakan artefak (gate, checksum, versi, skema, horizon, metadata, file hilang), data wajib/opsional, riwayat penjualan lintas sumber & jendela kalender.
- `backend/tests/unit/test_model_registry.py` (tanpa DB) dan `backend/tests/integration/test_predictions.py` (DB): status model, 422/404/503/500, prediksi 7d & 30d, `INSUFFICIENT_DATA`, tidak ada penulisan DB. Test ini melatih model **sintetis** sementara (`tests/ml_fixtures.py`); jika `kpop_ml` tidak terpasang, test tersebut di-*skip*.
- `frontend/src/components/prediction/prediction-view.test.tsx`: pemilihan album, payload API, hasil, state loading/empty/error/unavailable, grid responsif.

**Troubleshooting:** lihat [DEPLOYMENT.md](DEPLOYMENT.md) §4.1 untuk arti setiap `reason_code`. Setelah mengganti artefak, restart backend (model di-*cache* per proses).

## 9. Katalog K-pop & Integrasi Spotify / YouTube

### 9.1 Kredensial (hanya di `.env`, tidak pernah di kode, log, atau chat)
| Variabel | Cara mendapatkan |
| :--- | :--- |
| `MUSICBRAINZ_USER_AGENT` | Tidak perlu akun. Isi `NamaApp/versi ( kontak )`; MusicBrainz meminta kontak yang dapat dihubungi |
| `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` | https://developer.spotify.com/dashboard → *Create app* → *Settings*. Alur yang dipakai: *Client Credentials* (tanpa login pengguna) |
| `YOUTUBE_API_KEY` | Google Cloud Console → aktifkan *YouTube Data API v3* → *Credentials* → *API key*; batasi key ke API tersebut |
| `SYNC_API_TOKEN` | String acak panjang buatan sendiri (mis. `python -c "import secrets; print(secrets.token_urlsafe(32))"`) |

File: `.env` di root repo (di-*gitignore*). `.env.example` hanya berisi **nama** variabel tanpa nilai. Frontend tidak pernah menerima kredensial: semua panggilan Spotify/YouTube dilakukan backend.

### 9.2 Menjalankan sinkronisasi
```bash
cd backend
.venv/Scripts/alembic upgrade head                 # migrasi 0002 (aditif)
.venv/Scripts/kpop ingest catalog                   # ±12 menit untuk ±630 grup (1 req/detik)
.venv/Scripts/kpop ingest musicbrainz --from-catalog   # album; berjam-jam untuk seluruh katalog
.venv/Scripts/kpop ingest spotify-catalog           # butuh kredensial Spotify yang valid
```
Status (tanpa *credential*): `GET /api/v1/integrations/status` → status per integrasi, waktu sinkron terakhir, kuota YouTube, jumlah cakupan katalog, dan daftar `PENDING`.

### 9.3 Kuota & batas
- MusicBrainz: 1 permintaan/detik; *search* dibatasi 500 hasil per query (karena itu *discovery* dipecah per tahun debut).
- Spotify: *rate limit* 429 + `Retry-After` dihormati (retry terkontrol). Endpoint *batch* dan `top-tracks` dihapus Feb 2026; `popularity`/`followers` tidak tersedia (disimpan `NULL`).
- YouTube: hanya `channels.list`, `playlistItems.list`, `videos.list` (1 unit masing-masing; 3 unit per grup yang belum di-*cache*). `search.list` (100 unit) tidak pernah dipanggil. `quotaExceeded` → berhenti memanggil sampai tengah malam waktu Pasifik.

### 9.4 Tes API nyata
`pytest tests/live -m live` — otomatis *skip* bila kredensial tidak ada di `.env`. Tes YouTube memakai *opt-in* eksplisit hanya untuk panggilan verifikasi (2 unit); fitur aplikasi tetap nonaktif.
