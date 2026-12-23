# Deployment Plan — K-pop Machine Learning

Dokumen ini menguraikan arsitektur *deployment* untuk skala awal ~100 pengguna (`CONFIRMED`) serta pemilihan provider konkret yang masih berstatus **`PENDING`**.

> **Catatan Tahapan:** Pada **Stage 1–2**, sistem hanya men-deploy **Frontend (Next.js)**, **Backend API + Ingestion Jobs (FastAPI/Python)**, dan **PostgreSQL**. Stage 4 menambahkan *serving* artefak model ML (`.joblib`) di proses backend yang sama (§4); penyimpanan artefak jangka panjang masih `PENDING`.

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
| `APPLE_MUSIC_TEAM_ID`, `APPLE_MUSIC_KEY_ID` | untuk chart Apple Music | Team ID & Key ID MusicKit (10 karakter) |
| `APPLE_MUSIC_PRIVATE_KEY_PATH` | untuk chart Apple Music | *Secret*: path ke file `.p8` **di luar repo** (`*.p8` di-ignore). Hanya backend yang membaca |
| `APPLE_MUSIC_STOREFRONTS`, `APPLE_MUSIC_CHART_LIMIT`, `APPLE_MUSIC_MAX_PAGES` | tidak | Default `kr,id`, `200` (maks Apple), `5`. Lihat [INTEGRATIONS.md](INTEGRATIONS.md) |
| `YOUTUBE_API_KEY` | tidak | *Secret*; tidak digunakan aplikasi selama compliance `PENDING` (hanya tes `tests/live` yang memakainya) |
| `YOUTUBE_COMPLIANCE_APPROVED` | tidak | Default `false`; **jangan** diubah tanpa persetujuan tertulis |
| `YOUTUBE_DAILY_QUOTA_UNITS` | tidak | Default `2000`; batas unit/hari lokal (per proses) di bawah kuota default Google 10.000 |
| `YOUTUBE_CACHE_TTL_SECONDS` | tidak | Default `3600` (60–86400); cache in-memory tampilan YouTube live |
| `SYNC_API_TOKEN` | tidak | *Secret*; token Bearer untuk `POST /api/v1/sync/jobs/{name}`. Kosong = endpoint sinkronisasi nonaktif |
| `SCHEDULER_ENABLED_JOBS` | tidak | Mis. `musicbrainz_sync,catalog_sync`. Job Spotify selalu `BLOCKED` |
| `WATCHLIST_PATH` | tidak | File MBID artis yang dipantau |
| `RATE_LIMIT_PER_MINUTE` | tidak | Default `120`; limiter per proses (multi-instance butuh solusi terpusat) |
| `RANKING_TIE_METHOD`, `RANKING_MIN_COHORT_SIZE`, `RANKING_SPOTIFY_SIGNAL` | tidak | **`PENDING`** — job ranking terblokir sampai diisi pemilik proyek |
| `ML_MODEL_7D_PATH`, `ML_MODEL_30D_PATH` | tidak | Direktori run artefak Phase 3 (`.../sales_7d/<run_id>`) per horizon. Kosong = prediksi horizon itu `UNAVAILABLE`. Isi **hanya** untuk model yang lolos *promotion gate* dan disetujui pemilik proyek (Stage 4, §4) |

### 3.2 Environment variables — frontend
| Variabel | Keterangan |
| :--- | :--- |
| `NEXT_PUBLIC_API_BASE_URL` | URL publik backend (bukan *secret*) |

### 3.3 Scheduler
Cron (GitHub Actions atau PaaS Cron — `PENDING`) cukup memanggil:
```bash
alembic upgrade head            # saat rilis
kpop jobs run catalog_sync            # mis. mingguan: grup K-pop + member (MusicBrainz, ±12 menit)
kpop jobs run album_catalog_sync      # setelah catalog_sync: album + artwork (±1 jam)
kpop jobs run spotify_catalog_sync    # BLOCKED: tinjauan Spotify Developer Terms IV.3.1.1
kpop jobs run musicbrainz_sync  # hanya artis di config/watchlist.txt; tanpa file itu tidak memproses apa pun
kpop jobs run spotify_snapshot  # BLOCKED: tinjauan Spotify Developer Terms IV.3.1.1
kpop jobs run apple_music_charts      # harian: chart album Apple Music KR/ID (butuh APPLE_MUSIC_*)
kpop jobs run monthly_ranking   # BLOCKED sampai keputusan PENDING diisi
```
Job yang sama dapat dipicu lewat `POST /api/v1/sync/jobs/{name}` (hanya `catalog_sync`, `album_catalog_sync`, `spotify_catalog_sync`, `musicbrainz_sync`, `spotify_snapshot`; butuh `Authorization: Bearer $SYNC_API_TOKEN`). Job yang tidak tercantum di `SCHEDULER_ENABLED_JOBS` berstatus `skipped`; job YouTube `blocked`. Eksekusi tumpang-tindih dicegah dengan *PostgreSQL advisory lock*.

**Lock katalog bersama.** Semua yang menulis katalog MusicBrainz memakai satu lock yang sama, `catalog`: job `catalog_sync`, `album_catalog_sync`, `musicbrainz_sync`, dan `spotify_catalog_sync`, serta perintah manual `kpop ingest catalog`, `kpop ingest albums`, dan `kpop ingest musicbrainz`. Bila lock sedang dipegang, run berikutnya tidak menunggu. Run itu langsung berstatus `skipped` dengan `"reason": "already running"` dan `"lock": "catalog"`, dan tidak mengubah data. Lock dilepas saat run selesai, gagal, atau dihentikan dengan `Ctrl+C`. Bila proses dimatikan paksa, PostgreSQL melepasnya saat koneksi putus.

**Status dan exit code.** Perintah CLI menulis log ke stderr dan hasil JSON ke stdout. Field `status` di JSON dan exit code selalu sejalan:

| Status | Arti | Exit code |
| :--- | :--- | :--- |
| `succeeded` | Semua record diproses | `0` |
| `failed` | Tidak ada yang tersimpan, atau job berhenti karena error | `1` |
| `partial` | Sebagian record gagal. Yang berhasil tetap tersimpan, dan rinciannya ada di `ingestion_runs` | `3` |
| `skipped` | Tidak dijalankan: job tidak tercantum di `SCHEDULER_ENABLED_JOBS`, atau lock sedang dipegang | `4` |
| `blocked` | Tidak dijalankan: diblokir compliance atau keputusan yang masih PENDING | `5` |

Exit code `2` tetap berarti argumen perintah salah. Job `apple_music_charts` sengaja melaporkan storefront yang gagal sebagai `failed`, termasuk bila run-nya `partial`. Status di `ingestion_runs` tidak berubah. Contoh membaca hasil dari PowerShell:

```powershell
$out = & .\.venv\Scripts\kpop.exe jobs run catalog_sync 2>> sync.log
$code = $LASTEXITCODE
$result = ($out -join "`n") | ConvertFrom-Json
"status=$($result.status) exit=$code"
```

**Menjalankan ranking secara manual.** Tidak ada *worker* atau *cron* permanen di repo ini. Job hanya berjalan bila dipanggil, dan hanya bila namanya tercantum di `SCHEDULER_ENABLED_JOBS`.

Syarat agar `kpop jobs run monthly_ranking` menyimpan hasil:
1. `monthly_ranking` tercantum di `SCHEDULER_ENABLED_JOBS`. Bila tidak, statusnya `skipped`.
2. `RANKING_TIE_METHOD`, `RANKING_MIN_COHORT_SIZE`, dan `RANKING_SPOTIFY_SIGNAL` diisi oleh pemilik proyek. Bila belum, statusnya `blocked` (409 `RANKING_BLOCKED`).
3. Tersedia metrik di `external_platform_metrics` untuk bulan berjalan (UTC). Main Ranking membutuhkan Spotify **dan** YouTube. Album dengan satu sumber masuk PARTIAL SCORE.

Job menghitung bulan berjalan (UTC) sebagai `mtd`. Run baru menggantikan `is_latest` run sebelumnya untuk periode dan status yang sama.

Hasil dapat diperiksa dengan:
- `GET /api/v1/rankings/monthly?month=YYYY-MM&include_partial=true` (lihat `availability.data_readiness.blocking_reasons`)
- `SELECT period_month, ranking_status, total_albums_evaluated, calculated_at FROM ranking_runs ORDER BY calculated_at DESC;` **Job `youtube_retention` (penghapusan data) tidak boleh diaktifkan sebelum desain compliance final.**

---

## 4. Stage 4 — Serving Model ML

> Belum ada model yang lolos evaluasi, sehingga deployment saat ini berjalan dengan fitur prediksi `UNAVAILABLE` (tanpa variabel `ML_MODEL_*`). Bagian ini menjelaskan langkah aktivasi saat artefak sah tersedia.

1. **Runtime:** pasang paket ML ke environment backend: `pip install -e ../ml` (atau `pip install ./ml` di image). Versi scikit-learn di server **harus sama persis** dengan versi saat training (dicatat di `metadata.json`), jika tidak model ditolak (`LIBRARY_VERSION_MISMATCH`).
2. **Artefak:** salin direktori run (`model.joblib` + `metadata.json`) ke lokasi read-only yang hanya dapat ditulis operator. Artefak **tidak** di-commit ke Git; media penyimpanan (volume PaaS, object storage, registry) masih `PENDING`.
3. **Aktivasi:** set `ML_MODEL_7D_PATH` / `ML_MODEL_30D_PATH`, lalu restart backend (model di-*cache* per proses).
4. **Verifikasi:** `GET /api/v1/models/active` harus menunjukkan `status: AVAILABLE` beserta `model_version`; jika tidak, `reason_code` menjelaskan penyebabnya.
5. **Keamanan:** file joblib adalah pickle — jangan memuat artefak dari sumber tak tepercaya. Checksum SHA-256 hanya mendeteksi korupsi/pertukaran file.
6. **Sumber daya:** scikit-learn + pandas menambah ukuran image dan memori proses (perlu diukur terhadap batas *free tier* PaaS — `PENDING`).

### 4.1 Troubleshooting
| `reason_code` | Penyebab & tindakan |
| :--- | :--- |
| `NOT_CONFIGURED` | Variabel `ML_MODEL_<H>_PATH` kosong (kondisi saat ini). |
| `ML_RUNTIME_MISSING` | `kpop_ml`/scikit-learn belum dipasang di environment backend. |
| `ARTIFACT_NOT_FOUND` | Path salah atau `model.joblib`/`metadata.json` tidak ada. |
| `METADATA_INVALID`, `NOT_TRAINED`, `HORIZON_MISMATCH` | Direktori bukan run `TRAINED` untuk horizon tersebut. |
| `FEATURE_SCHEMA_MISMATCH` | Artefak dibuat dengan skema fitur lain — latih ulang dengan `kpop_ml` yang sama. |
| `PROMOTION_GATE_NOT_PASSED` | Model tidak mengalahkan kedua baseline; tidak boleh dilayani. |
| `LIBRARY_VERSION_MISMATCH` | Samakan versi scikit-learn dengan metadata. |
| `CHECKSUM_MISMATCH`, `LOAD_FAILED` | File rusak/berubah setelah training — salin ulang artefak asli. |

## 5. Lingkungan Lokal & Prasyarat Operasional

Belum ada deployment *production*. Langkah menjalankan lokal (Windows 11), daftar URL, dan troubleshooting ada di [README.md](../README.md#menjalankan-aplikasi-secara-lokal-windows-11); versi rinci dan checklist uji manual di [DEVELOPMENT_GUIDE.md §10](DEVELOPMENT_GUIDE.md).

| Aspek | Lokal (terverifikasi 15 Des 2026) | Production (`PENDING` provider) |
| :--- | :--- | :--- |
| Runtime | Python 3.13 (min 3.11), Node 24 (min 20), Docker Desktop | Sama; PostgreSQL terkelola 16+ |
| Database | `kpop-postgres` (Docker) di `localhost:5433` | `DATABASE_URL` dengan `sslmode=require` |
| Migrasi | `alembic upgrade head` (head `0005`, aditif) | Jalankan saat rilis sebelum backend baru dinyalakan |
| Data awal | `kpop ingest catalog` lalu `kpop ingest albums` (MusicBrainz + Cover Art Archive); tidak ada seed bawaan | Job `catalog_sync` lalu `album_catalog_sync` terjadwal |
| Secret | `.env` di root repo (gitignored) | *Secret manager* provider; jangan di image/repo |
| Frontend | `npm run dev` di http://localhost:3001 (port tetap; gagal bila port dipakai program lain) | `npm run build` lalu `npm run start` di balik HTTPS |
| Frontend → backend | `NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000`) + `ALLOWED_ORIGINS` (default `http://localhost:3001`) harus cocok | Sama, dengan domain HTTPS |

**Error integrasi yang perlu dipantau:**
- Spotify `400 invalid_client`: credential salah atau sudah di-*rotate*; perbarui secret lalu restart.
- YouTube `QUOTA_EXCEEDED`: tunggu reset pada tengah malam waktu Pasifik.
- MusicBrainz `503`: server sibuk; sudah di-retry otomatis.
