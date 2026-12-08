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
