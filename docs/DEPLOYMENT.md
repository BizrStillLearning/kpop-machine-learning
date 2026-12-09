# Deployment Plan — K-pop Machine Learning

Dokumen ini menguraikan arsitektur *deployment* untuk skala awal ~100 pengguna (`CONFIRMED`) serta pemilihan provider konkret yang masih berstatus **`PENDING`**.

> **Catatan Tahapan:** Pada **Stage 1–2**, sistem hanya men-deploy **Frontend (Next.js)**, **Backend API + Ingestion Jobs (FastAPI/Python)**, dan **PostgreSQL**. Penyimpanan serta *serving* artefak model ML (`.joblib`) berstatus **`DEFERRED` hingga Stage 4**.

---

## 1. Arsitektur Deployment (`CONFIRMED`)

- **Arsitektur Hosting (`CONFIRMED`):** **PaaS Terpisah**:
  - **Frontend:** Vercel (`RECOMMENDED`).
  - **Backend API:** Railway, Render, atau alternatif PaaS yang relevan (`RECOMMENDED`).
  - **PostgreSQL:** Neon atau Supabase (`RECOMMENDED`).
- **Scheduler (`CONFIRMED`):** **Scheduled Cron jobs** (pilihan implementasi: **GitHub Actions** atau **PaaS Cron**).
- **Environment & Keamanan:** Pemisahan `local` vs `production`; HTTPS wajib; seluruh *secrets* (`DATABASE_URL`, `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `YOUTUBE_API_KEY`, `MUSICBRAINZ_USER_AGENT`, `ALLOWED_ORIGINS`) disimpan pada *environment variables* terenkripsi.

---

## 2. Pemilihan Provider Konkret (`PENDING` Evaluasi Teknis)

Provider konkret **belum dikunci** sebelum evaluasi biaya, batas penggunaan (*free tier limits*), *cold start*, konektivitas, dan kompatibilitas *deployment*:

### 2.1 Hosting Provider Backend & Database (`PENDING`)
- **Kriteria Evaluasi:**
  1. **Biaya & Batas Free Tier:** Jam aktif bulanan, batas *compute/RAM*, dan batas penyimpanan PostgreSQL.
  2. **Cold Start:** Layanan *free tier* PaaS sering menidurkan container setelah idle, menyebabkan latensi awal 10–30 detik.
  3. **Konektivitas & Pooling:** Dukungan SSL wajib ke Neon/Supabase dan kompatibilitas IPv4/IPv6.
- **Rekomendasi Sementara (`RECOMMENDED`):** Vercel (Frontend) + Render/Railway (Backend) + Neon/Supabase (PostgreSQL), dengan verifikasi *free-tier limits* sebelum Stage 2 rilis.

### 2.2 Implementasi Scheduler Cron (`PENDING`)
- **Pilihan:** **GitHub Actions** (terjadwal via `cron` workflow) vs **PaaS Cron** (bawaan platform backend).
- **Rekomendasi Sementara (`RECOMMENDED`):** **GitHub Actions** untuk fleksibilitas tanpa biaya tambahan, dengan catatan memantau *schedule drift* dan akses jaringan ke database terkelola.

---

## 3. Prasyarat Deployment (Implementasi Aktual)

> Belum ada deployment yang dilakukan. Provider konkret tetap `PENDING`.

### 3.1 Environment variables — backend
| Variabel | Wajib | Keterangan |
| :--- | :--- | :--- |
| `APP_ENV` | ya | `local` / `test` / `production` |
| `DATABASE_URL` | ya | `postgresql+psycopg://...` (aktifkan SSL di provider terkelola, mis. `?sslmode=require`) |
| `ALLOWED_ORIGINS` | ya | Domain frontend (koma-separasi) |
| `LOG_LEVEL`, `LOG_FORMAT` | tidak | `json` direkomendasikan di produksi |
| `MUSICBRAINZ_USER_AGENT` | untuk ingestion MB | Format `App/versi ( kontak )` |
| `MUSICBRAINZ_MIN_INTERVAL_SECONDS`, `MUSICBRAINZ_RELEASE_TYPES` | tidak | Default `1.0` (minimum) & `album,ep` |
| `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` | untuk ingestion Spotify | *Secret* |
| `YOUTUBE_API_KEY` | tidak | *Secret*; tidak digunakan selama compliance `PENDING` |
| `YOUTUBE_COMPLIANCE_APPROVED` | tidak | Default `false`; **jangan** diubah tanpa persetujuan tertulis |
| `SCHEDULER_ENABLED_JOBS` | tidak | Mis. `musicbrainz_sync,spotify_snapshot` |
| `WATCHLIST_PATH` | tidak | File MBID artis yang dipantau |
| `RATE_LIMIT_PER_MINUTE` | tidak | Default `120`; limiter per proses (multi-instance butuh solusi terpusat) |
| `RANKING_TIE_METHOD`, `RANKING_MIN_COHORT_SIZE`, `RANKING_SPOTIFY_SIGNAL` | tidak | **`PENDING`** — job ranking terblokir sampai diisi pemilik proyek |

### 3.2 Environment variables — frontend
| Variabel | Keterangan |
| :--- | :--- |
| `NEXT_PUBLIC_API_BASE_URL` | URL publik backend (bukan *secret*) |

### 3.3 Scheduler
Cron (GitHub Actions atau PaaS Cron — `PENDING`) cukup memanggil:
```bash
alembic upgrade head            # saat rilis
kpop jobs run musicbrainz_sync  # mis. harian
kpop jobs run spotify_snapshot  # harian
kpop jobs run monthly_ranking   # BLOCKED sampai keputusan PENDING diisi
```
Job yang tidak tercantum di `SCHEDULER_ENABLED_JOBS` berstatus `skipped`; job YouTube `blocked`. Eksekusi tumpang-tindih dicegah dengan *PostgreSQL advisory lock*. Exit code `1` hanya untuk status `failed`. **Job `youtube_retention` (penghapusan data) tidak boleh diaktifkan sebelum desain compliance final.**
