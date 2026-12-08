# Development Guide — K-pop Machine Learning

Dokumen ini menjadi panduan struktur direktori, urutan implementasi bertahap (**Stage 1 → Stage 2**), dan standar pengembangan ketika implementasi disetujui.

> **Status:** Panduan persiapan (`RECOMMENDED`). Jangan menulis *source code* aplikasi, menginstal *dependencies*, atau membuat database sebelum dokumen perencanaan ini disetujui pemilik proyek.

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
├── ml/                                 # Stage 3 ML Research (DEFERRED — belum aktif di Stage 1-2)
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
