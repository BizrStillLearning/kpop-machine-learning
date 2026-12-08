# K-pop Machine Learning

Platform analitik dan machine learning untuk menganalisis performa album K-pop menggunakan data musik eksternal yang dapat diverifikasi serta pendekatan riset machine learning yang bertanggung jawab.

> **Strategi Pengembangan (`CONFIRMED`):** **Staged Development** (Pengembangan Bertahap)
> 1. **Stage 1 — Data Foundation:** Fondasi integrasi, *ingestion*, validasi, normalisasi, dan penyimpanan data (MusicBrainz API, Spotify Web API, YouTube Data API v3).
> 2. **Stage 2 — Core Application (Active):** Pengembangan fitur **Album Comparison** dan **Top Albums This Month** (berbasis **Digital Popularity / Engagement Ranking**: 50% Spotify + 50% YouTube, **bukan** *physical sales ranking*).
> 3. **Stage 3 — ML Research (`DEFERRED`):** Riset dataset legal, EDA, baseline, eksperimen, dan evaluasi model secara terpisah.
> 4. **Stage 4 — ML Integration (`DEFERRED`):** Integrasi model ke aplikasi hanya setelah dataset dan evaluasi memenuhi kriteria kelayakan.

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

### Deferred Features (Stage 3–4 — `DEFERRED`)
3. **Album Sales Prediction — 7 Days (`DEFERRED`)** — Tetap menjadi tujuan jangka panjang; tidak boleh diimplementasikan pada Stage 1–2.
4. **Album Sales Prediction — 30 Days (`DEFERRED`)** — Tetap menjadi tujuan jangka panjang; data penjualan bulan kalender tidak boleh dianggap sebagai penjualan 30 hari pertama pascarilis.

---

## Usulan Technology Stack (`RECOMMENDED`)

| Layer | Teknologi Usulan | Tahap Penggunaan | Status |
| :--- | :--- | :--- | :--- |
| **Frontend** | Next.js, TypeScript, Tailwind CSS (PaaS: Vercel) | Stage 2 | `RECOMMENDED` (PaaS terpisah `CONFIRMED`; provider konkret `PENDING`) |
| **Backend API** | Python, FastAPI (PaaS: Railway/Render/alt) | Stage 1–2 | `RECOMMENDED` (PaaS terpisah `CONFIRMED`; provider konkret `PENDING`) |
| **Database** | PostgreSQL (PaaS: Neon/Supabase) | Stage 1–2 | `RECOMMENDED` (PaaS terpisah `CONFIRMED`; provider konkret `PENDING`) |
| **Scheduler** | Scheduled Cron (GitHub Actions / PaaS Cron) | Stage 1–2 | `CONFIRMED` (Cron jobs); provider konkret `PENDING` |
| **Data Processing** | Python, Pandas, NumPy | Stage 1 & 3 | `RECOMMENDED` |
| **Machine Learning** | Scikit-learn, Joblib | Stage 3–4 (`DEFERRED`) | `RECOMMENDED` |
| **Lisensi Repo** | MIT License (*source code* saja) | Seluruh tahap | `CONFIRMED` |

---

## Struktur Dokumentasi

| Dokumen | Deskripsi Singkat |
| :--- | :--- |
| [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md) | Latar belakang, strategi *Staged Development*, keputusan `CONFIRMED`, dan *remaining `PENDING`* |
| [docs/PRD.md](docs/PRD.md) | Product Requirements Document untuk fitur aktif (Stage 2) dan fitur *deferred* (Stage 3–4) |
| [docs/SYSTEM_ARCHITECTURE.md](docs/SYSTEM_ARCHITECTURE.md) | Arsitektur bertahap, desain *Data Foundation* Stage 1, snapshot, dan retensi YouTube |
| [docs/TECH_STACK.md](docs/TECH_STACK.md) | Evaluasi teknologi usulan, *trade-off*, dan lisensi MIT |
| [docs/DATA_DOCUMENTATION.md](docs/DATA_DOCUMENTATION.md) | Riset sumber data, audit dataset historis, spesifikasi metrik Spotify/YouTube, & retensi YouTube |
| [docs/MODEL_DOCUMENTATION.md](docs/MODEL_DOCUMENTATION.md) | Spesifikasi masalah ML (`DEFERRED`), target, fitur, dan pencegahan *data leakage* |
| [docs/MODEL_TRAINING.md](docs/MODEL_TRAINING.md) | Alur kerja training (`DEFERRED`), *temporal validation*, dan *model versioning* |
| [docs/MODEL_EVALUATION.md](docs/MODEL_EVALUATION.md) | Metrik evaluasi (`DEFERRED`), strategi baseline, dan *promotion gate* |
| [docs/API_SPECIFICATION.md](file:///C:/Users/AbidzarDzakwanSahudi/Project/kpop-machine-learning/docs/API_SPECIFICATION.md) | Kontrak REST API FastAPI (`POST /api/v1/albums/compare`, dll.) untuk Stage 2 & Stage 4 (`DEFERRED`) |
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
