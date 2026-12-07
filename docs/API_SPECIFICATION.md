# API Specification — K-pop Machine Learning

Dokumen ini merancang kontrak REST API untuk backend **FastAPI** (`RECOMMENDED`). Seluruh endpoint menggunakan prefix `/api/v1` dan format JSON.

> **Status:** Rancangan awal (`RECOMMENDED`). Belum ada implementasi kode pada tahap ini.

---

## 1. Konvensi Umum (`RECOMMENDED`)

- **Base URL:** `/api/v1`
- **Format Tanggal/Waktu:** ISO-8601 UTC (`YYYY-MM-DDTHH:MM:SSZ` untuk timestamp, `YYYY-MM-DD` untuk tanggal rilis).
- **Format Error Standar:**
  ```json
  {
    "error": {
      "code": "ALBUM_NOT_FOUND",
      "message": "Album dengan ID yang diminta tidak ditemukan.",
      "details": null
    }
  }
  ```
- **Transparansi Sumber:** Setiap respons metrik wajib menyertakan `source` dan `last_updated_at`.

---

## 2. Daftar Endpoint MVP

### 2.1 Health & Metadata Sistem
- **`GET /api/v1/health`**
  - Memeriksa status layanan API, koneksi PostgreSQL, dan status ketersediaan model aktif (`7d` dan `30d`).
- **`GET /api/v1/models/active`**
  - Mengembalikan metadata model aktif saat ini (`model_version`, `target_horizon`, `target_source`, `evaluation_metrics`, `trained_at`, dan daftar `limitations`).

---

### 2.2 Katalog Album & Artis (Pendukung UI)
- **`GET /api/v1/albums`**
  - Query params: `search`, `artist_id`, `release_year`, `page` (default `1`), `limit` (default `20`, max `100`).
  - Mengembalikan daftar ringkas album untuk pencarian dan pemilihan di fitur Prediction & Comparison.
- **`GET /api/v1/albums/{album_id}`**
  - Mengembalikan detail lengkap album: metadata, daftar lagu (`songs`), observasi penjualan fisik terpisah per sumber (`Hanteo` vs `Circle`), serta metrik Spotify & YouTube terbaru.

---

### 2.3 Fitur 1: Album Sales Prediction (`CONFIRMED`)
- **`POST /api/v1/predictions/sales`**
  - Menghasilkan prediksi akumulasi penjualan **7 hari** dan **30 hari** secara terpisah.
  - **Request Body (Opsi A — Berdasarkan `album_id`):**
    ```json
    {
      "album_id": "uuid-album"
    }
    ```
  - **Request Body (Opsi B — Skenario Pra-Rilis Terstruktur, `RECOMMENDED`):**
    ```json
    {
      "artist_id": "uuid-artist",
      "release_type": "mini_album",
      "track_count": 6,
      "release_date": "2027-01-15",
      "version_count": 3
    }
    ```
  - **Response (`200 OK`):**
    ```json
    {
      "album_id": "uuid-album",
      "predictions": {
        "horizon_7d": {
          "predicted_sales": 145000,
          "uncertainty_interval": { "low": 112000, "high": 188000, "method": "empirical_residual_p10_p90" },
          "target_source": "PENDING_SOURCE_CONFIRMATION",
          "model_version": "v1.0.0-7d"
        },
        "horizon_30d": {
          "predicted_sales": 198000,
          "uncertainty_interval": { "low": 150000, "high": 260000, "method": "empirical_residual_p10_p90" },
          "target_source": "PENDING_SOURCE_CONFIRMATION",
          "model_version": "v1.0.0-30d"
        }
      },
      "feature_cutoff_date": "2027-01-15",
      "limitations_notice": "Prediksi hanya menggunakan fitur pra-rilis dan tidak memperhitungkan event mendadak pascarilis."
    }
    ```

---

### 2.4 Fitur 2: Album Comparison (`CONFIRMED`)
- **`GET /api/v1/albums/compare`**
  - Query params: `album_ids` (comma-separated UUIDs, minimal 2, maksimal 4 — `RECOMMENDED`).
  - **Aturan Respons:**
    - Memisahkan penjualan fisik berdasarkan sumber (`hanteo` vs `circle`) dan horizon (`7d`, `30d`, `cumulative`).
    - Jika metrik tertentu tidak tersedia, kembalikan `null` dengan `availability_status: "UNAVAILABLE"` (bukan `0`).
    - Menyertakan *historical sales series* jika tersedia untuk perbandingan grafik.
    - Menyertakan disclaimer pada metrik Spotify (`popularity_score` bukan jumlah stream aktual).

---

### 2.5 Fitur 3: Top Albums This Month (`CONFIRMED`)
- **`GET /api/v1/rankings/monthly`**
  - Query params:
    - `month`: Format `YYYY-MM` (default bulan berjalan).
    - `status`: `mtd` (*month-to-date*) atau `finalized` (opsional; otomatis mengembalikan status resmi bulan tersebut).
    - `limit`: default `20`, max `100`.
  - **Response (`200 OK`):**
    - `period`: `"2026-12"`
    - `ranking_status`: `"mtd"` atau `"finalized"`
    - `methodology`: `{ "weights": { "physical_sales": 0.60, "spotify": 0.25, "youtube": 0.15 }, "weights_status": "RECOMMENDED_PENDING_APPROVAL", "normalization": "PENDING", "missing_data_policy": "PENDING" }`
    - `last_updated_at`: timestamp pembaruan terakhir.
    - `items`: daftar album dengan `rank`, `composite_score`, serta *breakdown* skor dan nilai mentah per dimensi (penjualan fisik, Spotify, YouTube) lengkap dengan status ketersediaan masing-masing.

---

## 3. Keamanan & Rate Limiting (`RECOMMENDED`)

- **Autentikasi Pengguna:** Tidak diperlukan untuk akses baca publik pada skala 100 pengguna (`NOT APPLICABLE` untuk MVP). Endpoint administratif/ingestion (jika ada) harus diproteksi atau dijalankan hanya via CLI/internal job (`RECOMMENDED`).
- **Rate Limiting:** Terapkan batas wajar per IP (misal 60 req/menit) pada endpoint inferensi ML (`POST /predictions/sales`) untuk mencegah penyalahgunaan komputasi.
- **CORS:** Dibatasi hanya untuk domain Next.js frontend yang sah.
