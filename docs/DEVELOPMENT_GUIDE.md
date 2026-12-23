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

> Panduan lengkap Windows 11 (prerequisites, env, database, URL, troubleshooting, checklist uji manual): **§10**.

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
npm run dev                                                       # http://localhost:3001 (port terpakai? lihat §10)
```

### Perintah operator (`kpop`)
| Perintah | Fungsi |
| :--- | :--- |
| `kpop db-check` | Cek koneksi database |
| `kpop ingest musicbrainz --artist-mbid <MBID> [--from-watchlist]` | Ingest artis + *release group* (butuh `MUSICBRAINZ_USER_AGENT`) |
| `kpop ingest spotify-snapshot [--album-id <UUID>]` | Snapshot Spotify untuk album yang sudah dipetakan — **BLOCKED** sampai tinjauan Spotify Developer Terms IV.3.1.1 (lihat `SPOTIFY_FEASIBILITY_REPORT.md`) |
| `kpop link-spotify album|artist <UUID> <SPOTIFY_ID>` | Pemetaan manual ID Spotify yang sudah diverifikasi operator |
| `kpop jobs list` / `kpop jobs run <job> [--dry-run]` | Daftar & eksekusi job terjadwal |
| `kpop ingest catalog [--limit N] [--query Q]` | Impor grup K-pop + member dari MusicBrainz (default: tag `k-pop`, debut ≥ 2012, satu query per tahun) |
| `kpop ingest albums [--artist-id <UUID>] [--limit N]` | **Katalog album** semua grup katalog + artwork Cover Art Archive (±1 jam untuk ±630 grup; satu *browse* berhalaman per grup) |
| `kpop ingest musicbrainz --from-catalog` | Jalur lama per *release group* (jauh lebih lambat); gunakan `ingest albums` |
| `kpop ingest spotify-catalog [--artist-id <UUID>]` | Tautkan artis/album/track katalog ke Spotify (ID & UPC saja) — **BLOCKED** sampai tinjauan Spotify Developer Terms IV.3.1.1 (lihat `SPOTIFY_FEASIBILITY_REPORT.md`) |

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
.venv/Scripts/kpop ingest spotify-catalog           # BLOCKED: tinjauan Spotify Developer Terms
```
Status (tanpa *credential*): `GET /api/v1/integrations/status` → status per integrasi, waktu sinkron terakhir, kuota YouTube, jumlah cakupan katalog, dan daftar `PENDING`.

### 9.3 Kuota & batas
- MusicBrainz: 1 permintaan/detik; *search* dibatasi 500 hasil per query (karena itu *discovery* dipecah per tahun debut).
- Spotify: *rate limit* 429 + `Retry-After` dihormati (retry terkontrol). Endpoint *batch* dan `top-tracks` dihapus Feb 2026; `popularity`/`followers` tidak tersedia (disimpan `NULL`).
- YouTube: hanya `channels.list`, `playlistItems.list`, `videos.list` (1 unit masing-masing; 3 unit per grup yang belum di-*cache*). `search.list` (100 unit) tidak pernah dipanggil. `quotaExceeded` → berhenti memanggil sampai tengah malam waktu Pasifik.

### 9.4 Tes API nyata
`pytest tests/live -m live` — otomatis *skip* bila kredensial tidak ada di `.env`. Tes YouTube memakai *opt-in* eksplisit hanya untuk panggilan verifikasi (2 unit); fitur aplikasi tetap nonaktif.

## 10. Panduan Lengkap Menjalankan Aplikasi Lokal (Windows 11)

Diverifikasi 15 Desember 2026 di Windows 11 (PowerShell). Ringkasan yang sama (Requirements → Troubleshooting) ada di [README.md](../README.md#menjalankan-aplikasi-secara-lokal-windows-11). Semua perintah dijalankan dari root repo kecuali disebutkan lain.

### 10.1 Prerequisites
| Software | Versi minimum | Versi yang diverifikasi | Catatan |
| :--- | :--- | :--- | :--- |
| Python | 3.11 (`requires-python >=3.11`) | 3.13.0 | Untuk backend & `ml/` |
| Node.js + npm | 20 LTS (rekomendasi) | 24.19.0 | Next.js 16.5.1 |
| Docker Desktop (Compose v2) | — | 27.4.0 / Compose 2.31 | Menjalankan PostgreSQL 16 (`postgres:16-alpine`) |
| Git | — | — | |

PostgreSQL **tidak** perlu dipasang native: container `kpop-postgres` memakai port host **5433** (bukan 5432) agar tidak bentrok dengan instalasi lain. Saat container pertama kali dibuat, skrip `infra/postgres/init/01-create-test-db.sql` membuat database `kpop_test` untuk test suite.

### 10.2 Environment Setup
1. Lokasi file: **`.env` di root repo** (`kpop-machine-learning/.env`). Backend juga membaca `backend/.env` bila ada; untuk variabel yang sama, `.env` di root yang dipakai. Kedua file di-*gitignore*.
2. Buat file `.env`. `.env.example` **tidak ikut repo** (di-*gitignore* atas pilihan pemilik repo). Bila Anda punya salinan lokalnya, jalankan `Copy-Item .env.example .env`. Bila tidak, buat `.env` di root repo dengan isi berikut, lalu isi nilai yang kosong di editor. Jangan menempelkan nilai *secret* ke chat, issue, log, atau screenshot.
   ```dotenv
   APP_ENV=local
   DATABASE_URL=postgresql+psycopg://kpop:kpop_local_password@localhost:5433/kpop
   ALLOWED_ORIGINS=http://localhost:3001
   MUSICBRAINZ_USER_AGENT=KpopML/0.5 ( kontak-anda )
   SPOTIFY_CLIENT_ID=
   SPOTIFY_CLIENT_SECRET=
   YOUTUBE_API_KEY=
   YOUTUBE_COMPLIANCE_APPROVED=false
   SYNC_API_TOKEN=
   ```
   Kredensial database di atas adalah kredensial lokal Docker dari `infra/docker-compose.yml`, bukan *secret* produksi.
3. Frontend (opsional): `Copy-Item frontend\.env.local.example frontend\.env.local`. Tanpa file ini, frontend memakai `http://localhost:8000`. Variabel `NEXT_PUBLIC_*` terlihat di browser, jadi **jangan** taruh *secret* di sana.
4. Variabel minimum untuk menjalankan semua fitur lokal:

| Variabel | Nilai lokal | Wajib? |
| :--- | :--- | :--- |
| `DATABASE_URL` | `postgresql+psycopg://kpop:kpop_local_password@localhost:5433/kpop` (default) | tidak (default sudah benar) |
| `ALLOWED_ORIGINS` | `http://localhost:3001` (default) | hanya bila frontend dijalankan di port lain |
| `MUSICBRAINZ_USER_AGENT` | `NamaApp/versi ( kontak )` | untuk impor katalog/album |
| `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` | dari Spotify Dashboard | untuk sinkronisasi Spotify |
| `YOUTUBE_API_KEY` | dari Google Cloud | untuk tes API YouTube (fitur tampilan tetap PENDING) |
| `YOUTUBE_COMPLIANCE_APPROVED` | `false` | **jangan** diubah tanpa keputusan tertulis pemilik proyek |
| `SYNC_API_TOKEN` | string acak | hanya bila memakai `POST /api/v1/sync/jobs/{name}` |

Daftar lengkap: [DEPLOYMENT.md §3.1](DEPLOYMENT.md). Cara mendapatkan credential: §9.1. Untuk memeriksa variabel terbaca **tanpa** menampilkan nilainya:
```powershell
cd backend
.\.venv\Scripts\python -c "from app.core.config import Settings as S; s=S(); print('spotify', s.spotify_configured, '| youtube_key', bool(s.youtube_api_key.get_secret_value()), '| mb_ua', bool(s.musicbrainz_user_agent))"
```

### 10.3 Database Setup
```powershell
docker compose -f infra/docker-compose.yml up -d     # membuat/menjalankan kpop-postgres (DB kpop + kpop_test)
docker ps --filter name=kpop-postgres                # status harus "healthy"
cd backend
python -m venv .venv                                 # sekali saja
.\.venv\Scripts\pip install -e ".[dev]"              # sekali saja / setelah dependency berubah
.\.venv\Scripts\pip install -e ..\ml                 # opsional (runtime prediksi Stage 4)
.\.venv\Scripts\alembic upgrade head                 # migrasi (head = 0005)
.\.venv\Scripts\alembic current                      # harus "0005 (head)"
.\.venv\Scripts\kpop db-check                        # {"database": "ok"}
```
**Initial data.** Repo tidak membawa *seed* data (tidak ada katalog bawaan). Data diisi dari sumber asli:
```powershell
.\.venv\Scripts\kpop ingest catalog                                # ±12 menit, ±630 grup + member (MusicBrainz)
.\.venv\Scripts\kpop ingest albums                                 # album + artwork semua grup (±1 jam)
.\.venv\Scripts\kpop ingest albums --artist-id <UUID>             # album satu grup (cepat)
.\.venv\Scripts\kpop ingest spotify-catalog                        # BLOCKED: tinjauan Spotify Developer Terms
```
Semua perintah *idempotent* (aman diulang, tidak membuat duplikat). Sinkronisasi katalog mengikuti MusicBrainz, jadi membership, relasi label, dan lagu yang tidak lagi ditemukan di sumber **dihapus** dari database lokal. Lagu hanya dihapus bila tracklist sumber lengkap ([LOCAL_BACKUP_GUIDE.md §7](LOCAL_BACKUP_GUIDE.md)). Semua sinkronisasi katalog, baik job maupun `kpop ingest`, memakai satu lock bersama. Status dan exit code dijelaskan di [DEPLOYMENT.md](DEPLOYMENT.md). Buat backup terlebih dahulu ([LOCAL_BACKUP_GUIDE.md](LOCAL_BACKUP_GUIDE.md)). Data tersimpan di volume Docker, jadi tetap ada setelah restart. **Jangan** menjalankan `docker compose down -v`: opsi `-v` menghapus volume database.

### 10.4 Running the Application
Gunakan dua terminal PowerShell terpisah dan biarkan keduanya tetap terbuka.

**Backend (terminal 1)**
```powershell
cd backend
.\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
**Frontend (terminal 2)**
```powershell
cd frontend
npm ci                      # sekali saja (sesuai package-lock.json)
npm run dev                 # http://localhost:3001; berhenti dengan error bila port 3001 sudah dipakai
```
**Scheduler / background worker:** tidak ada proses worker permanen. Job dijalankan *on-demand* lewat `kpop jobs run <job>` atau cron (lihat [DEPLOYMENT.md §3.3](DEPLOYMENT.md)). Untuk penggunaan lokal, worker tidak perlu dijalankan.

**Seluruh aplikasi (urutan):** jalankan Docker Desktop, lalu `docker compose -f infra/docker-compose.yml up -d`, lalu backend (terminal 1), lalu frontend (terminal 2).

**Menjalankan ulang setelah komputer restart:**
1. Buka Docker Desktop dan tunggu sampai berstatus *running*.
2. Jalankan `docker compose -f infra/docker-compose.yml up -d` dari root repo. Data tidak hilang karena tersimpan di volume Docker.
3. Terminal 1: `cd backend; .\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`
4. Terminal 2: `cd frontend; npm run dev`
5. Tidak perlu `pip install`, `npm install`, migrasi, atau impor ulang, kecuali dependency atau migrasi berubah setelah `git pull`. Dalam kasus itu jalankan `pip install -e ".[dev]"`, `npm install`, dan `alembic upgrade head`.

**Menghentikan aplikasi:**
1. Tekan `Ctrl+C` di terminal backend dan di terminal frontend.
2. Hentikan database dengan `docker compose -f infra/docker-compose.yml stop`. Data tetap tersimpan. **Jangan** memakai `down -v`.

### 10.5 Local URLs
| Layanan | URL |
| :--- | :--- |
| Frontend | http://localhost:3001 |
| Direktori grup | http://localhost:3001/groups |
| Katalog album | http://localhost:3001/albums |
| Detail album | http://localhost:3001/albums/{id} |
| Backend API | http://localhost:8000/api/v1 |
| API documentation (Swagger) | http://localhost:8000/docs |
| Health check | http://localhost:8000/api/v1/health |
| Status integrasi | http://localhost:8000/api/v1/integrations/status |
| PostgreSQL | `localhost:5433`, DB `kpop` (tes: `kpop_test`), user `kpop` |

### 10.6 Troubleshooting
| Gejala | Penyebab & solusi |
| :--- | :--- |
| `error during connect ... dockerDesktopLinuxEngine` | Docker Desktop belum berjalan. Buka Docker Desktop, tunggu status *running*, lalu ulangi `docker compose ... up -d`. Bila muncul `Internal Server Error` saat menarik image, tunggu 30–60 detik lalu ulangi |
| `kpop db-check` → `unavailable` / `connection refused` | Container mati (`docker ps`), port bukan 5433, atau `DATABASE_URL` salah. Periksa `docker logs kpop-postgres` |
| Port sudah dipakai (`Port 3001 is already in use by another program`, `address already in use`) | Cek pemakai port: `netstat -ano \| findstr :3001` (atau `:8000`) lalu `Get-Process -Id <PID>`. Tutup program itu dengan cara normalnya. Bila tidak bisa, jalankan frontend sementara di port lain (`npx next dev -p 3002`) dan tambahkan origin itu ke `ALLOWED_ORIGINS`. `npm run dev` sengaja tidak pindah port otomatis. Next.js juga menolak instance kedua di folder yang sama ("Another next dev server is already running"): hentikan instance lama terlebih dulu |
| Missing environment variables | `MUSICBRAINZ_USER_AGENT is required` → isi di `.env`. `SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET are required` → isi credential. Cek dengan perintah di §10.2. Baris `KEY=` (kosong) dianggap tidak diisi |
| Dependency installation error | Pastikan Python ≥ 3.11 (`python --version`) dan venv aktif via path `.\.venv\Scripts\...`. Ulangi `pip install -e ".[dev]"`. Frontend: hapus `node_modules` lalu `npm install`. Gunakan Node ≥ 20 |
| Spotify `400 invalid_client` | Client ID/Secret salah, sudah di-*rotate*, atau app dihapus. Buka Spotify Developer Dashboard → app → *Settings* → salin Client ID dan *View client secret* (atau *Rotate*), lalu perbarui `.env` dan restart backend. Verifikasi dengan `.\.venv\Scripts\pytest tests/live -m live` |
| Spotify `429` | Rate limit; klien sudah retry dengan `Retry-After`. Jalankan ulang nanti bila tetap gagal |
| YouTube `QUOTA_EXCEEDED` | Kuota harian (Google: 10.000 unit; batas lokal `YOUTUBE_DAILY_QUOTA_UNITS`) habis. Tunggu reset pada tengah malam waktu Pasifik (15.00 WIB; 14.00 WIB saat *daylight saving* AS), atau naikkan batas lokal secara wajar. Restart backend juga mereset penghitung lokal, tetapi **tidak** mereset kuota Google |
| Halaman YouTube menampilkan "PENDING" | Ini perilaku yang benar: `YOUTUBE_COMPLIANCE_APPROVED=false` sampai ada keputusan pemilik proyek |
| Frontend: "Tidak dapat terhubung ke server API" / error CORS di console | Backend tidak berjalan di 8000, `NEXT_PUBLIC_API_BASE_URL` salah (restart `npm run dev` setelah mengubahnya), atau origin frontend tidak ada di `ALLOWED_ORIGINS` (restart backend setelah mengubahnya) |
| Migration error | Jalankan `alembic current`. Bila `Can't locate revision`, Anda berada di branch tanpa migrasi tersebut: checkout branch yang benar. Bila tabel/kolom sudah ada, jangan `drop` data: periksa dengan `alembic check` dan minta bantuan. **Jangan** menjalankan `alembic downgrade` pada DB yang berisi data penting (downgrade `0002` menghapus kolom katalog) |

### 10.7 Manual Testing Guide (browser)
Lakukan berurutan. Catat nomor langkah, URL, perilaku yang terlihat, dan screenshot (tanpa credential) bila hasil berbeda.

| # | Buka | Tindakan | Hasil yang diharapkan |
| :--- | :--- | :--- | :--- |
| 1 | http://localhost:8000/api/v1/health | — | `"status": "ok"`, `database.status = "ok"` |
| 2 | http://localhost:8000/docs | Buka `GET /api/v1/groups` → *Try it out* → *Execute* | 200, `total_items` > 0 |
| 3 | http://localhost:8000/api/v1/integrations/status | — | Status per integrasi, jumlah grup ±628, **tidak** ada nilai credential |
| 4 | http://localhost:3001 | Tekan F12 → tab *Console* | Beranda tampil, status sistem "ok", tidak ada error merah |
| 5 | http://localhost:3001/groups | Tunggu daftar | Kartu grup tampil, teks "N grup ditemukan", catatan sumber MusicBrainz |
| 6 | /groups | Pilih Generasi "Gen 4" | Semua kartu berlabel "Gen 4", jumlah berubah |
| 7 | /groups | Pilih Tipe "Boy group" | Kartu berlabel "Boy group" saja |
| 8 | /groups | Kosongkan filter, ketik "TWICE" | Muncul TWICE. Ketik juga nama alternatif (mis. Hangul) |
| 9 | /groups | Ketik "zzzzzz" | "Grup tidak ditemukan" |
| 10 | /groups | Klik "Berikutnya" | Halaman 2 tampil |
| 11 | Klik kartu "NewJeans" atau "IVE" | — | Detail grup: nama, generasi, status, debut, member saat ini & mantan member |
| 12 | Detail grup | Lihat kartu "Album" | Grid album beserta artwork (atau "No cover" bila tidak ada artwork), jumlah album, dan link "Buka di Katalog Album" |
| 12a | http://localhost:3001/albums | Ketik grup "ITZY", lalu pilih Tipe "EP" dan Tahun "2019" | Hanya EP ITZY tahun 2019; kosongkan filter → album dari banyak grup |
| 12b | /albums | Klik nama grup pada kartu album | Membuka detail grup tersebut |
| 12c | /albums | Klik artwork atau judul album | Detail album: cover besar, tracklist, link Spotify/MusicBrainz bila ada, status metrik, catatan video YouTube PENDING |
| 12d | Semua halaman, lebar < 1024px | Klik ikon menu, lalu tekan Tab | Menu seluler terbuka; fokus terlihat (ring ungu); "Lewati ke konten utama" muncul saat Tab pertama |
| 13 | Detail grup | Klik "Buka di Spotify" / "Buka channel" / "MusicBrainz" | Tab baru ke halaman yang benar |
| 14 | Detail grup | Lihat kartu "Video YouTube" | Pemberitahuan PENDING compliance (perilaku yang benar saat ini) |
| 15 | http://localhost:3001/groups/00000000-0000-0000-0000-000000000000 | — | "Grup tidak ditemukan" |
| 16 | /compare | Cari album dari dua grup berbeda (mis. "ITZY" lalu "aespa"), pilih, bandingkan | Tabel perbandingan; nilai yang tidak tersedia bertuliskan "Data Tidak Tersedia" (bukan 0) |
| 17 | /rankings | — | Pemberitahuan ranking `BLOCKED` (keputusan PENDING) |
| 18 | /predictions | — | Status model `UNAVAILABLE` (belum ada model yang disetujui) |
| 19 | Hentikan backend (Ctrl+C), muat ulang /groups | — | Pesan error koneksi + tombol "Coba lagi"; nyalakan lagi backend lalu klik "Coba lagi" |

## 11. Alur Data Grup → Album → Fitur

```
MusicBrainz search/lookup ──kpop ingest catalog──▶ artists (grup + member) + artist_memberships
MusicBrainz release browse ─kpop ingest albums───▶ albums (+ songs, barcode, catalog_synced_at)
Cover Art Archive flags (pada data rilis MB) ────▶ albums.cover_image_url (hanya bila front tersedia)
Spotify Web API ───────────kpop ingest spotify-catalog▶ spotify_artist_id / spotify_album_id / cover Spotify
                                     │
            GET /api/v1/groups*, GET /api/v1/albums*, POST /albums/compare, /rankings, /predictions
                                     │
      /groups, /groups/[id], /albums (Katalog Album), /compare, /rankings, /predictions
```

- Tidak ada ID atau filter yang di-*hardcode*. Semua fitur membaca tabel yang sama. Pengujian manual sebelumnya hanya menampilkan IVE/NewJeans karena hanya dua grup itu yang album-nya pernah di-*ingest*.
- Klasifikasi: album disimpan pada grup hanya bila grup adalah **artis utama** (kredit pertama) *release group*. Rilisan solo member atau kolaborasi yang hanya mencantumkan grup sebagai *featured* tidak dimasukkan.
- Tes E2E terhadap stack yang sedang berjalan dan database asli: `.\.venv\Scripts\pytest tests/e2e -m e2e` (otomatis *skip* bila backend mati; *read-only*).
