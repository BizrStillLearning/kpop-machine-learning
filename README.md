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

**Status fitur:** aktif — Direktori Grup K-pop (filter generasi/tipe + pencarian), Katalog Album (`/albums`), Album Comparison, pencarian, status sistem; terbatas — Top Albums This Month (perhitungan `BLOCKED`, data YouTube `DISABLED`); belum tersedia — prediksi penjualan (`UNAVAILABLE` tanpa model yang disetujui; lihat [docs/DEVELOPMENT_GUIDE.md](docs/DEVELOPMENT_GUIDE.md) §8).

---

## Menjalankan Aplikasi Secara Lokal (Windows 11)

Semua perintah di bawah diverifikasi pada 15 Desember 2026 di Windows 11 (PowerShell). Jalankan dari root repo kecuali disebutkan lain. Panduan yang lebih rinci, termasuk checklist uji manual lengkap, ada di [docs/DEVELOPMENT_GUIDE.md §10](docs/DEVELOPMENT_GUIDE.md).

### Requirements
| Software | Versi minimum | Diverifikasi | Fungsi |
| :--- | :--- | :--- | :--- |
| Python | 3.11 | 3.13.0 | Backend FastAPI dan pipeline ML `ml/` |
| Node.js + npm | Node 20 | Node 24.19.0 | Frontend Next.js 16 (package manager: **npm**, lockfile `frontend/package-lock.json`) |
| Docker Desktop (Compose v2) | — | 27.4.0 | Menjalankan PostgreSQL 16 (`postgres:16-alpine`) |
| Git | — | — | Mengunduh repository |

PostgreSQL tidak perlu dipasang native. Container `kpop-postgres` memakai port host **5433**.

### Installation
```powershell
git clone https://github.com/BizrStillLearning/kpop-machine-learning.git
cd kpop-machine-learning

# Backend (Python virtualenv)
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -e ".[dev]"
.\.venv\Scripts\pip install -e ..\ml          # runtime prediksi (Stage 4); opsional
cd ..

# Frontend (npm; lockfile frontend/package-lock.json)
cd frontend
npm install        # atau `npm ci` untuk instalasi persis sesuai lockfile
cd ..
```

### Environment Configuration
| File | Lokasi | Isi |
| :--- | :--- | :--- |
| `.env` | root repo (`kpop-machine-learning/.env`) | Konfigurasi backend dan credential. Di-*gitignore* |
| `frontend/.env.local` | folder `frontend/` | Opsional. Hanya `NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000`). Nilai `NEXT_PUBLIC_*` terlihat di browser, jadi jangan isi *secret* |

Buat `.env` di root repo dengan isi berikut, lalu isi nilai yang kosong di editor:
```dotenv
APP_ENV=local
DATABASE_URL=postgresql+psycopg://kpop:kpop_local_password@localhost:5433/kpop
ALLOWED_ORIGINS=http://localhost:3001
MUSICBRAINZ_USER_AGENT=NamaApp/0.1 ( kontak-anda )
SPOTIFY_CLIENT_ID=
SPOTIFY_CLIENT_SECRET=
YOUTUBE_API_KEY=
YOUTUBE_COMPLIANCE_APPROVED=false
SYNC_API_TOKEN=
```
Kredensial database di atas adalah kredensial lokal Docker dari `infra/docker-compose.yml`, bukan *secret* produksi. Frontend opsional: `Copy-Item frontend\.env.local.example frontend\.env.local`.

| Variabel | Wajib? | Keterangan |
| :--- | :--- | :--- |
| `DATABASE_URL` | tidak | Default sudah menunjuk ke container lokal |
| `ALLOWED_ORIGINS` | tidak | Origin frontend untuk CORS; default `http://localhost:3001` |
| `MUSICBRAINZ_USER_AGENT` | ya, untuk impor katalog | Format `NamaApp/versi ( kontak )`; tanpa akun |
| `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` | untuk sinkronisasi Spotify | Lihat cara mendapatkannya di bawah |
| `YOUTUBE_API_KEY` | untuk tes API YouTube | Fitur YouTube tetap nonaktif (PENDING compliance) |
| `YOUTUBE_COMPLIANCE_APPROVED` | — | Biarkan `false`. Hanya boleh diubah dengan keputusan tertulis pemilik proyek |
| `SYNC_API_TOKEN` | tidak | Hanya untuk `POST /api/v1/sync/jobs/{name}` |

Daftar lengkap variabel ada di [docs/DEPLOYMENT.md §3.1](docs/DEPLOYMENT.md).

**Spotify credentials:**
1. Buka https://developer.spotify.com/dashboard dan login.
2. Pilih *Create app*, isi nama dan deskripsi, lalu simpan.
3. Buka *Settings*. Salin *Client ID*, lalu klik *View client secret* dan salin *Client Secret*.
4. Tempel keduanya ke `.env`, lalu restart backend. Aplikasi memakai *Client Credentials Flow*, jadi tidak ada login pengguna.

**YouTube API Key:**
1. Buka https://console.cloud.google.com dan buat atau pilih project.
2. Aktifkan *YouTube Data API v3* di *APIs & Services → Library*.
3. Buat key di *APIs & Services → Credentials → Create credentials → API key*.
4. Batasi key ke *YouTube Data API v3*, lalu tempel ke `YOUTUBE_API_KEY` di `.env`.

Jangan menempelkan nilai credential ke chat, issue, log, atau screenshot. Untuk memeriksa variabel terbaca **tanpa** menampilkan nilainya:
```powershell
cd backend
.\.venv\Scripts\python -c "from app.core.config import Settings as S; s=S(); print('spotify', s.spotify_configured, '| youtube_key', bool(s.youtube_api_key.get_secret_value()), '| mb_ua', bool(s.musicbrainz_user_agent))"
```

### Database Setup
```powershell
docker compose -f infra/docker-compose.yml up -d     # membuat kpop-postgres; DB kpop dan kpop_test dibuat otomatis
docker ps --filter name=kpop-postgres                # status harus "healthy"
cd backend
.\.venv\Scripts\alembic upgrade head                 # menjalankan semua migrasi
.\.venv\Scripts\alembic current                      # harus "0005 (head)"
.\.venv\Scripts\kpop db-check                        # {"database": "ok"}
```
Koneksi diatur oleh `DATABASE_URL` di `.env`. Repo **tidak** membawa seed data. Data awal diambil dari sumber asli:
```powershell
.\.venv\Scripts\kpop ingest catalog                  # grup K-pop + member dari MusicBrainz (±12 menit)
.\.venv\Scripts\kpop ingest albums                   # album/EP + artwork Cover Art Archive (±1 jam)
.\.venv\Scripts\kpop ingest spotify-catalog          # BLOCKED: tinjauan Spotify Developer Terms
```
Perintah ingestion aman diulang dan tidak membuat duplikat. Namun sinkronisasi katalog mengikuti MusicBrainz: membership, relasi label, dan lagu yang tidak lagi ditemukan di MusicBrainz **dihapus** dari database lokal. Buat backup sebelum menjalankannya, sesuai [docs/LOCAL_BACKUP_GUIDE.md](docs/LOCAL_BACKUP_GUIDE.md). Verifikasi isi database:
```powershell
docker exec kpop-postgres psql -U kpop -d kpop -c "select count(*) from artists where catalog_synced_at is not null; select count(*) from albums;"
```

### Running the Application
Panduan harian dari laptop mati, termasuk cara memeriksa dan menghentikan setiap layanan, ada di [docs/LOCAL_RUN_GUIDE.md](docs/LOCAL_RUN_GUIDE.md).

Jalankan setiap layanan di terminal PowerShell terpisah, dengan urutan berikut.

1. **PostgreSQL:** buka Docker Desktop, tunggu sampai berstatus *running*, lalu jalankan `docker compose -f infra/docker-compose.yml up -d` dari root repo.
2. **Backend FastAPI (terminal 1):**
   ```powershell
   cd backend
   .\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
3. **Frontend Next.js (terminal 2):**
   ```powershell
   cd frontend
   npm run dev
   ```
   Frontend berjalan di **http://localhost:3001**. Port ini ditetapkan di script `dev` (`next dev -p 3001`). Port 3000 sengaja tidak dipakai karena sering terpakai aplikasi lain (mis. `gowa.exe` dari Coucou). Next.js tidak akan pindah ke port lain secara diam-diam. Bila port 3001 sudah dipakai program lain, `npm run dev` berhenti dengan pesan error (lihat Troubleshooting).
4. **Scheduler / worker:** tidak ada proses worker permanen. Job dijalankan *on-demand*, misalnya `.\.venv\Scripts\kpop jobs run album_catalog_sync` dari folder `backend`. Job hanya berjalan bila namanya tercantum di `SCHEDULER_ENABLED_JOBS`. Penjadwalan cron dijelaskan di [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Untuk penggunaan lokal, worker tidak perlu dijalankan.

**Setelah komputer restart:** ulangi langkah 1–3. Instalasi, migrasi, dan impor data tidak perlu diulang, karena data tersimpan di volume Docker. Setelah `git pull` yang mengubah dependency atau migrasi, jalankan `pip install -e ".[dev]"`, `npm ci`, dan `alembic upgrade head`.

**Menghentikan aplikasi:** tekan `Ctrl+C` di terminal backend dan frontend, lalu jalankan `docker compose -f infra/docker-compose.yml stop`. **Jangan** memakai `docker compose down -v`, karena opsi `-v` menghapus volume database.

### Local Application URLs
| Layanan | URL |
| :--- | :--- |
| Frontend | http://localhost:3001 |
| Groups Directory | http://localhost:3001/groups |
| Albums Catalog | http://localhost:3001/albums |
| Album Detail | http://localhost:3001/albums/{id} |
| Top Albums This Month | http://localhost:3001/rankings |
| Album Comparison | http://localhost:3001/compare |
| Album Sales Prediction | http://localhost:3001/predictions |
| Backend API | http://localhost:8000/api/v1 |
| API documentation (Swagger) | http://localhost:8000/docs |
| Health check | http://localhost:8000/api/v1/health |
| Status integrasi (tanpa credential) | http://localhost:8000/api/v1/integrations/status |
| Contoh: daftar album | http://localhost:8000/api/v1/albums?artist=ITZY&release_type=ep |
| Contoh: status model | http://localhost:8000/api/v1/models/active |
| PostgreSQL | `localhost:5433`, DB `kpop`, user `kpop` |

### Feature Guide
| Fitur | Cara memakai | Status |
| :--- | :--- | :--- |
| **Groups Directory** (`/groups`) | Cari nama grup, lalu filter generasi (Gen 3–5) atau tipe. Klik kartu grup untuk melihat detail: member, label saat ini/sebelumnya, album beserta artwork, dan tautan platform | Aktif; data MusicBrainz, belum diverifikasi ke sumber resmi (lihat [docs/METADATA.md](docs/METADATA.md)) |
| **Albums Catalog** (`/albums`) | Cari judul album, lalu filter grup/artis, tahun rilis, dan tipe (Album/EP). Klik nama grup untuk membuka detailnya. Dari detail grup, "Buka di Katalog Album" menampilkan album grup itu saja | Aktif; 1.706 album dari 361 grup |
| **Top Albums This Month** (`/rankings`) | Pilih bulan untuk melihat ranking bulan tersebut | **Terbatas:** perhitungan `BLOCKED` sampai keputusan `PENDING` diambil (cara menangani nilai seri, ukuran kohort minimum, metode sinyal Spotify). Data YouTube nonaktif (PENDING compliance). Karena *Complete Data Default*, tidak ada album yang masuk ranking utama. Halaman menampilkan alasannya |
| **Album Detail** (`/albums/{id}`) | Klik artwork atau judul album di mana pun. Menampilkan cover besar, grup, tipe, tanggal, tracklist, link Spotify/MusicBrainz, dan status metrik. Tombol "Bandingkan album ini" membuka `/compare` | Aktif. Video terkait PENDING (YouTube compliance) |
| **Album Comparison** (`/compare`) | Cari album dari seluruh katalog, pilih 2–4 album (boleh dari grup berbeda), lalu klik bandingkan. URL hasil dapat dibagikan | Aktif. Metadata album (tanggal, tipe, jumlah lagu, artwork) tampil. Metrik Spotify kosong karena credential ditolak dan `popularity` sudah dihapus dari Spotify API; metrik YouTube PENDING. Nilai kosong tidak diganti 0 |
| **Album Sales Prediction** (`/predictions`) | Pilih album dan horizon 7 atau 30 hari | **Tidak tersedia:** belum ada dataset penjualan berlisensi, sehingga tidak ada model terlatih. API mengembalikan `503 MODEL_UNAVAILABLE`, dan halaman menampilkan statusnya. Tidak ada prediksi palsu |

### Troubleshooting
| Gejala | Solusi |
| :--- | :--- |
| `Port 3001 is already in use by another program` | `npm run dev` sengaja berhenti, tidak pindah ke port lain. Cari pemakainya: `netstat -ano \| findstr :3001`, lalu `Get-Process -Id <PID>` dan `Get-CimInstance Win32_Process -Filter "ProcessId=<PID>" \| Select Name,CommandLine`. Bila itu dev server lama proyek ini (`node.exe ... kpop-machine-learning\frontend\...next...`), hentikan dengan `Stop-Process -Id <PID>`. Bila itu aplikasi lain, tutup aplikasi itu dengan cara normalnya atau ubah port-nya di pengaturan aplikasi tersebut. Bila tidak bisa, jalankan frontend sementara secara eksplisit dengan `npx next dev -p 3002` dan tambahkan `http://localhost:3002` ke `ALLOWED_ORIGINS` |
| Database connection error (`kpop db-check` → `unavailable`) | Pastikan Docker Desktop berjalan dan `docker ps` menampilkan `kpop-postgres` *healthy*. Port harus 5433. Periksa `DATABASE_URL` dan `docker logs kpop-postgres` |
| Missing environment variables | Pesan seperti `MUSICBRAINZ_USER_AGENT is required` berarti variabel itu belum diisi di `.env`. Baris `KEY=` kosong dianggap tidak diisi. Cek dengan perintah di Environment Configuration |
| Spotify `400 invalid_client` | Client ID/Secret salah, sudah di-*rotate*, atau app dihapus. Salin ulang dari Spotify Dashboard → app → *Settings*, perbarui `.env`, restart backend. Verifikasi dengan `.\.venv\Scripts\pytest tests/live -m live` dari folder `backend` |
| YouTube `QUOTA_EXCEEDED` | Kuota harian habis. Tunggu reset pada tengah malam waktu Pasifik (15.00 WIB) |
| YouTube "PENDING" / `DISABLED_PENDING_COMPLIANCE` | Perilaku yang benar. Fitur YouTube menunggu keputusan compliance pemilik proyek; jangan ubah `YOUTUBE_COMPLIANCE_APPROVED` |
| Migration error | Jalankan `alembic current`. `Can't locate revision` berarti branch Anda tidak memiliki migrasi itu: checkout branch yang benar. Jangan menjalankan `alembic downgrade` pada database yang berisi data penting |
| Frontend tidak dapat mengakses backend ("Tidak dapat terhubung ke server API" atau error CORS) | Pastikan backend berjalan di port 8000 (buka http://localhost:8000/api/v1/health). Periksa `NEXT_PUBLIC_API_BASE_URL`, lalu restart `npm run dev`. Pastikan origin frontend ada di `ALLOWED_ORIGINS`, lalu restart backend |
| Prediksi "model tidak tersedia" | Perilaku yang benar tanpa model yang disetujui. Model hanya dapat dilayani setelah dataset berlisensi tersedia dan artefak `ml/` lolos *promotion gate*; lihat `ML_MODEL_7D_PATH` / `ML_MODEL_30D_PATH` di [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) dan [ml/README.md](ml/README.md) |

### Testing
```powershell
cd backend;  .\.venv\Scripts\pytest -m "not live and not e2e"    # unit + integrasi (DB kpop_test)
             .\.venv\Scripts\pytest tests/e2e -m e2e              # E2E terhadap aplikasi yang sedang berjalan (read-only)
cd ..\ml;    .\.venv\Scripts\pytest                               # pipeline ML (fixture sintetis)
cd ..\frontend; npm test; npm run lint; npm run build
```

---

## Struktur Dokumentasi

| Dokumen | Deskripsi Singkat |
| :--- | :--- |
| [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) | Identitas visual, token warna, tipografi, dan komponen UI |
| [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md) | Status aktual Spotify/YouTube/Apple Music, cara konfigurasi Apple Music, dan rekomendasi metodologi ranking (PENDING) |
| [docs/METADATA.md](docs/METADATA.md) | Definisi metadata grup/album, sumber, status verifikasi, dan aturan label/agensi |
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
