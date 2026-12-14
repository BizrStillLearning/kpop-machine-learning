# K-pop Machine Learning

Platform analitik dan machine learning untuk menganalisis performa album K-pop menggunakan data musik eksternal yang dapat diverifikasi serta pendekatan riset machine learning yang bertanggung jawab.

> **Strategi Pengembangan (`CONFIRMED`):** **Staged Development** (Pengembangan Bertahap)
> 1. **Stage 1 — Data Foundation:** Fondasi integrasi, *ingestion*, validasi, normalisasi, dan penyimpanan data (MusicBrainz API, Spotify Web API, YouTube Data API v3).
> 2. **Stage 2 — Core Application (Active):** Pengembangan fitur **Album Comparison** dan **Top Albums This Month** (berbasis **Digital Popularity / Engagement Ranking**: 50% Spotify + 50% YouTube, **bukan** *physical sales ranking*).
> 3. **Stage 3 — ML Research (`DEFERRED`):** Riset dataset legal, EDA, baseline, eksperimen, dan evaluasi model secara terpisah.
> 4. **Stage 4 — ML Integration:** Jalur integrasi model ke aplikasi sudah dibangun; prediksi hanya aktif setelah dataset dan evaluasi memenuhi kriteria kelayakan (saat ini `UNAVAILABLE`).

---

## Tujuan Proyek (`CONFIRMED`)

- Membangun portfolio yang menunjukkan kemampuan praktis di bidang data engineering, full-stack development, dan machine learning.
- Mengeksplorasi penerapan machine learning pada industri musik K-pop secara metodologis dan jujur terhadap keterbatasan data.
- Menggunakan sumber data yang dapat diverifikasi, transparan, dan patuh terhadap lisensi serta *Terms of Service*.
- Merancang arsitektur yang mudah dipelihara dan siap dikembangkan menjadi proyek open source (~100 pengguna awal) dengan lisensi **MIT License** (`CONFIRMED` untuk *source code* proyek; **tidak** mencakup hak redistribusi data/API pihak ketiga).

---

## Ruang Lingkup Fitur (`CONFIRMED`)

### Active Development (Stage 2)
1. **Album Comparison** — Membandingkan 2–4 album melalui `POST /api/v1/albums/compare` berdasarkan metadata, metrik Spotify (*popularity score* 0–100 & *followers* — bukan stream aktual), dan metrik YouTube (*views*, *likes*, *comments* — bukan penjualan fisik), lengkap dengan sumber dan waktu pembaruan.
2. **Top Albums This Month** — **Engagement-Based Digital Popularity / Engagement Ranking** (50% Spotify, 50% YouTube, *Percentile Rank*, kebijakan *Complete Data Default* + *Partial Ranking* berlabel `PARTIAL SCORE`) menggunakan data terverifikasi tanpa penjualan fisik di Stage 2.

### Album Sales Prediction (Stage 4 — terintegrasi, belum ada model)
3. **Album Sales Prediction — 7 Days** — Endpoint & halaman `/predictions` tersedia; status **`UNAVAILABLE`** sampai ada model yang lolos *promotion gate*.
4. **Album Sales Prediction — 30 Days** — Sama seperti di atas; target adalah 30 hari pertama pascarilis, bukan penjualan bulan kalender.

---

## Usulan Technology Stack (`RECOMMENDED`)

| Layer | Teknologi Usulan | Tahap Penggunaan | Status |
| :--- | :--- | :--- | :--- |
| **Frontend** | Next.js, TypeScript, Tailwind CSS (PaaS: Vercel) | Stage 2 | `RECOMMENDED` (PaaS terpisah `CONFIRMED`; provider konkret `PENDING`) |
| **Backend API** | Python, FastAPI (PaaS: Railway/Render/alt) | Stage 1–2 | `RECOMMENDED` (PaaS terpisah `CONFIRMED`; provider konkret `PENDING`) |
| **Database** | PostgreSQL (PaaS: Neon/Supabase) | Stage 1–2 | `RECOMMENDED` (PaaS terpisah `CONFIRMED`; provider konkret `PENDING`) |
| **Scheduler** | Scheduled Cron (GitHub Actions / PaaS Cron) | Stage 1–2 | `CONFIRMED` (Cron jobs); provider konkret `PENDING` |
| **Data Processing** | Python, Pandas, NumPy | Stage 1 & 3 | `RECOMMENDED` |
| **Machine Learning** | Scikit-learn, Joblib, Pandas, NumPy | Stage 3 (pipeline riset `ml/`), Stage 4 (inferensi di backend) | `RECOMMENDED` |
| **Lisensi Repo** | MIT License (*source code* saja) | Seluruh tahap | `CONFIRMED` |

---

## Status Implementasi (Desember 2026)

| Komponen | Status |
| :--- | :--- |
| Stage 1 — Data Foundation | **Selesai**: 9 entitas + migrasi Alembic, adapter MusicBrainz & Spotify (diuji dengan *mock*), pipeline ingestion *idempotent*, `ingestion_runs`, scheduler CLI |
| Stage 2 — Album Comparison | **Selesai**: pencarian, seleksi 2–4 album, `POST /api/v1/albums/compare`, tampilan tabel + grafik, URL dapat dibagikan |
| Stage 2 — Top Albums This Month | **Halaman & API selesai; perhitungan ranking `BLOCKED`** sampai keputusan `PENDING` (*ties*, *min cohort*, metode Spotify) diambil |
| Katalog Grup K-pop (Gen 3–5) | **Selesai (Desember 2026)**: impor dari MusicBrainz (628 grup, 1.594 artis member per 14 Des 2026), migrasi `0002`, `GET /api/v1/groups*`, halaman `/groups` & `/groups/[id]`. Cakupan dibatasi pada grup bertag `k-pop` di MusicBrainz — **bukan** jaminan katalog lengkap |
| Katalog Album | **Selesai**: 1.706 album/EP dari 361 grup (MusicBrainz), artwork Cover Art Archive untuk 1.691 album, halaman `/albums` (cari, filter grup/tahun/tipe), album pada detail grup, dan Album Comparison lintas grup. 267 grup belum memiliki album/EP di MusicBrainz |
| Spotify (katalog) | Kode selesai (tautan artis/album via ID & UPC saja). **Kredensial lokal ditolak Spotify (`invalid_client`)** — sinkronisasi Spotify belum pernah berhasil dijalankan |
| YouTube Data API | **`DISABLED / PENDING`** kepatuhan *Developer Policies* & *Derived Metrics Policy*. Tampilan live (tanpa penyimpanan) siap di balik `YOUTUBE_COMPLIANCE_APPROVED`; panggilan API nyata terverifikasi lewat `tests/live` |
| Spotify `popularity`/`followers` | **Risiko**: dihapus dari Web API (changelog Feb 2026); disimpan `NULL` bila tidak tersedia |
| Stage 3 — ML Research | **Dimulai (branch `stage-3-ml-research`)**: audit ulang dataset → **`NO-GO`** (tidak ada data penjualan berlisensi); pipeline riset offline `ml/` selesai & diuji; **tidak ada model terlatih** |
| Stage 4 — ML Integration | **Integrasi selesai, prediksi `UNAVAILABLE`**: `GET /api/v1/models/active`, `POST /api/v1/predictions/sales`, halaman `/predictions`, loader artefak dengan validasi gate/checksum/versi. **Tidak ada model** yang dapat dilayani karena Phase 3 tidak menghasilkan artefak (dataset `NO-GO`) |

### Quick Start (Windows 11, PowerShell)
**Prerequisites:** Python ≥ 3.11, Node.js ≥ 20, Docker Desktop. **Env:** buat `.env` di root repo dari template di [DEVELOPMENT_GUIDE §10.2](docs/DEVELOPMENT_GUIDE.md). `.env.example` tidak ikut repo. Credential hanya disimpan di `.env`, yang di-gitignore.
```powershell
docker compose -f infra/docker-compose.yml up -d                 # PostgreSQL 16 di localhost:5433
cd backend; python -m venv .venv; .\.venv\Scripts\pip install -e ".[dev]"; .\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\kpop ingest catalog                              # data awal grup K-pop (±12 menit, sekali)
.\.venv\Scripts\uvicorn app.main:app --port 8000                   # terminal 1
cd ..\frontend; npm install; npm run dev -- -p 3001              # terminal 2
```
| URL | Fungsi |
| :--- | :--- |
| http://localhost:3001 | Frontend (`/groups` = direktori grup) |
| http://localhost:8000/docs | API documentation |
| http://localhost:8000/api/v1/health | Health check |
| http://localhost:8000/api/v1/integrations/status | Status Spotify/YouTube/katalog (tanpa credential) |

Bila frontend memakai port selain 3000, origin-nya harus ada di `ALLOWED_ORIGINS`. Panduan lengkap mencakup database, troubleshooting, cara menghentikan aplikasi, dan checklist uji manual: [docs/DEVELOPMENT_GUIDE.md §10](docs/DEVELOPMENT_GUIDE.md).

**Status fitur:** aktif — Direktori Grup K-pop (filter generasi/tipe + pencarian), Katalog Album (`/albums`), Album Comparison, pencarian, status sistem; terbatas — Top Albums This Month (perhitungan `BLOCKED`, data YouTube `DISABLED`); belum tersedia — prediksi penjualan (`UNAVAILABLE` tanpa model yang disetujui; lihat [docs/DEVELOPMENT_GUIDE.md](docs/DEVELOPMENT_GUIDE.md) §8).
Detail perintah, testing, dan variabel lingkungan: [docs/DEVELOPMENT_GUIDE.md](docs/DEVELOPMENT_GUIDE.md) §4–§6 dan [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) §3.

---

## Struktur Dokumentasi

| Dokumen | Deskripsi Singkat |
| :--- | :--- |
| [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md) | Latar belakang, strategi *Staged Development*, keputusan `CONFIRMED`, dan *remaining `PENDING`* |
| [docs/PRD.md](docs/PRD.md) | Product Requirements Document untuk fitur aktif (Stage 2) dan fitur *deferred* (Stage 3–4) |
| [docs/SYSTEM_ARCHITECTURE.md](docs/SYSTEM_ARCHITECTURE.md) | Arsitektur bertahap, desain *Data Foundation* Stage 1, snapshot, dan retensi YouTube |
| [docs/TECH_STACK.md](docs/TECH_STACK.md) | Evaluasi teknologi usulan, *trade-off*, dan lisensi MIT |
| [docs/DATA_DOCUMENTATION.md](docs/DATA_DOCUMENTATION.md) | Riset sumber data, audit dataset historis, spesifikasi metrik Spotify/YouTube, & retensi YouTube |
| [docs/MODEL_DOCUMENTATION.md](docs/MODEL_DOCUMENTATION.md) | Spesifikasi masalah ML, target, fitur, pencegahan *data leakage*, dan integrasi Stage 4 (§8) |
| [docs/MODEL_TRAINING.md](docs/MODEL_TRAINING.md) | Alur kerja training (`DEFERRED`), *temporal validation*, dan *model versioning* |
| [docs/MODEL_EVALUATION.md](docs/MODEL_EVALUATION.md) | Metrik evaluasi (`DEFERRED`), strategi baseline, dan *promotion gate* |
| [docs/API_SPECIFICATION.md](docs/API_SPECIFICATION.md) | Kontrak REST API FastAPI (`POST /api/v1/albums/compare`, dll.) untuk Stage 2 & Stage 4 (prediksi: `/models/active`, `/predictions/sales`) |
| [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) | Skema PostgreSQL (9 entitas aktif Stage 1–2 termasuk `album_videos` & `ranking_runs`; ML `DEFERRED`) |
| [docs/DEVELOPMENT_GUIDE.md](docs/DEVELOPMENT_GUIDE.md) | Struktur direktori rencana, urutan implementasi Stage 1–2, dan standar kode |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Arsitektur PaaS terpisah (`CONFIRMED`), evaluasi provider (`PENDING`), & scheduler Cron |
| [docs/AGENTS.md](docs/AGENTS.md) | Panduan kerja, batasan, dan aturan keras bagi agen AI maupun kontributor |

---

## Konvensi Status Keputusan

- **`CONFIRMED`**: Keputusan yang sudah disetujui secara eksplisit oleh pemilik proyek.
- **`RECOMMENDED`**: Usulan teknis yang belum disetujui sebagai keputusan final.
- **`PENDING`**: Detail yang masih membutuhkan keputusan atau verifikasi lebih lanjut.
- **`DEFERRED`**: Fitur atau pekerjaan yang sengaja ditunda ke tahap berikutnya.
- **`NOT APPLICABLE`**: Hal yang tidak relevan untuk tahap saat ini.
