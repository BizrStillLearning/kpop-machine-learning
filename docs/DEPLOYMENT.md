# Deployment Plan — K-pop Machine Learning

Dokumen ini menguraikan strategi *deployment* awal yang realistis dan hemat biaya untuk skala ~100 pengguna (`CONFIRMED`), dengan fokus pada kemudahan pemeliharaan.

> **Status:** Perencanaan (`RECOMMENDED` / `PENDING`). Belum ada infrastruktur yang dijalankan atau di-deploy pada tahap ini.

---

## 1. Arsitektur Deployment Target (`RECOMMENDED`)

Untuk ~100 pengguna awal dan tujuan portfolio/penelitian, proyek tidak memerlukan Kubernetes atau orkestrasi terdistribusi yang mahal.

| Komponen | Opsi Deployment yang Direkomendasikan | Status |
| :--- | :--- | :--- |
| **Frontend (Next.js)** | Vercel (atau container Node.js di VPS yang sama) | `RECOMMENDED` |
| **Backend API (FastAPI)** | Docker container di VPS tunggal / PaaS (Railway / Render / Fly.io) | `RECOMMENDED` |
| **Database (PostgreSQL)** | Managed PostgreSQL (Supabase / Neon / RDS kecil) atau container terkelola dengan backup otomatis | `RECOMMENDED` |
| **Model Artifacts (`.joblib`)** | Bundled di image/volume read-only Backend atau Object Storage (S3/R2) untuk skala lebih lanjut | `RECOMMENDED` |

---

## 2. Manajemen Environment & Konfigurasi

Pemisahan tiga environment standar:
1. **`local` (Development):** Menggunakan PostgreSQL lokal (Docker) dan dataset sampel terkurasi.
2. **`staging` (Opsional / Pre-release):** Menguji migrasi Alembic dan model versi baru sebelum *active*.
3. **`production` (Portfolio Live):** HTTPS wajib aktif di seluruh endpoint publik.

### Environment Variables Utama yang Dibutuhkan
- `DATABASE_URL` (koneksi PostgreSQL)
- `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` (hanya di backend/ingestion)
- `YOUTUBE_API_KEY` (hanya di backend/ingestion)
- `MUSICBRAINZ_USER_AGENT` (format: `AppName/Version (contact@email)`)
- `MODEL_ARTIFACT_DIR` (path direktori artefak `.joblib`)
- `ALLOWED_ORIGINS` (daftar domain frontend untuk CORS)

---

## 3. Strategi Rilis Model ML ke Produksi (`RECOMMENDED`)

1. Model dilatih **secara offline** (di mesin lokal atau CI/CD runner terjadwal), bukan di dalam server API yang sedang melayani trafik.
2. Artefak `.joblib` + `metadata.json` diverifikasi checksum SHA-256-nya dan diunggah ke penyimpanan artefak.
3. Metadata versi didaftarkan ke tabel `model_versions` dengan `is_active = FALSE`, diuji melalui endpoint validasi, lalu diaktifkan (`is_active = TRUE`).
4. Rollback model cukup dilakukan dengan mengembalikan flag `is_active = TRUE` ke `model_version` sebelumnya.

---

## 4. Monitoring, Logging, & Backup (`RECOMMENDED`)

- **Structured Logging:** Backend FastAPI mencatat log JSON (latensi endpoint, error rate, `model_version` yang melayani prediksi, serta sisa kuota/error dari API eksternal).
- **Scheduled Jobs:** Job sinkronisasi YouTube wajib memastikan kepatuhan *refresh/purge* 30 hari (`expires_at`).
- **Database Backup:** Snapshot harian otomatis untuk PostgreSQL agar data kurasi penjualan fisik dan riwayat observasi tidak hilang.

---

## 5. Keputusan Terbuka (`PENDING`)

- Pemilihan penyedia hosting final (VPS tunggal vs PaaS seperti Render/Railway + Vercel) menunggu persetujuan anggaran/preferensi pemilik proyek.
