# API Specification — K-pop Machine Learning

Dokumen ini merancang kontrak REST API untuk backend **FastAPI** (`RECOMMENDED`). Seluruh endpoint menggunakan prefix `/api/v1` dan format JSON.

> **Status:** Rancangan kontrak API (`RECOMMENDED` untuk detail skema JSON; method & path utama Stage 2 `CONFIRMED`). Endpoint prediksi ML berstatus **`DEFERRED` (Stage 4)**.

---

## 1. Konvensi Umum (`RECOMMENDED`)

- **Base URL:** `/api/v1`
- **Format Tanggal/Waktu:** ISO-8601 UTC (`YYYY-MM-DDTHH:MM:SSZ` untuk timestamp, `YYYY-MM-DD` untuk tanggal rilis).
- **Format Error Standar:**
  ```json
  {
    "error": {
      "code": "VALIDATION_ERROR",
      "message": "Deskripsi error yang jelas.",
      "details": null
    }
  }
  ```
- **Transparansi Sumber:** Setiap blok metrik menyertakan `source`, `data_status` (`VALID`, `STALE`, `EXPIRED`, `UNAVAILABLE`), dan `last_updated_at`.

---

## 2. Endpoint Aktif — Stage 2 (`CONFIRMED`)

### 2.1 `GET /api/v1/health`
- Memeriksa status API, koneksi PostgreSQL, dan `last_successful_ingestion_at` per sumber (`musicbrainz`, `spotify`, `youtube`).

### 2.2 `GET /api/v1/albums`
- **Query Params:** `search`, `artist_id` (UUID), `release_year`, `release_month` (`YYYY-MM`), `sort_by` (`release_date` | `spotify_popularity`), `order` (`asc` | `desc`), `page` ($\ge 1$, default `1`), `limit` (`1..100`, default `20`).
- **Response:** Metadata pagination (`page`, `limit`, `total_items`, `total_pages`) dan array `items` ringkas.

### 2.3 `GET /api/v1/albums/{id}`
- **Path Param:** `id` (UUID valid; `422` jika format tidak valid, `404` jika tidak ditemukan).
- **Response:** Detail lengkap album, daftar `songs`, daftar `album_videos`, metrik Spotify & YouTube terbaru lengkap dengan `data_status`, `last_updated_at`, serta *disclaimer* metrik. *(Tidak menyertakan penjualan fisik sebagai metrik aktif Stage 2).*

### 2.4 `POST /api/v1/albums/compare` (`CONFIRMED`)
- **Request Body (JSON):**
  ```json
  {
    "album_ids": [
      "11111111-1111-1111-1111-111111111111",
      "22222222-2222-2222-2222-222222222222"
    ]
  }
  ```
- **Aturan Validasi (`CONFIRMED`):**
  - Minimal **2** album, maksimal **4** album.
  - **Tidak boleh ada ID duplikat** (`422` jika ada duplikasi).
  - Seluruh elemen wajib berformat **UUID valid** (`422` jika tidak valid).
  - Jika ada satu atau lebih ID yang tidak ditemukan di database, kembalikan `404` (atau format error standar yang mencantumkan `missing_album_ids` secara konsisten — detail struktur `PENDING`).
- **Catatan Frontend:** Halaman Next.js dapat menggunakan *query parameter* URL (misal `/compare?ids=...`) agar tautan dapat dibagikan, lalu mengirimkan daftar ID tersebut ke backend melalui `POST /api/v1/albums/compare`.
- **Aturan Response:**
  - Menyertakan `spotify_metrics` (`popularity`, `artist_followers`, *disclaimer*: bukan jumlah stream aktual) dan `youtube_metrics` (`view_count`, `like_count`, `comment_count` dari video utama, *disclaimer*: bukan penjualan fisik).
  - Jika metrik tidak tersedia (`UNAVAILABLE` / `EXPIRED`), kembalikan `null` (**bukan** `0`).

### 2.5 `GET /api/v1/rankings/monthly` (`CONFIRMED`)
- **Query Params:**
  - `month`: Format `YYYY-MM` (default bulan berjalan).
  - `status`: `mtd` | `finalized` (opsional).
  - `include_partial`: Boolean (default `false` untuk menampilkan *Main Ranking* saja; jika `true`, mengembalikan *Partial Ranking* pada array terpisah agar tidak tercampur).
  - `page` ($\ge 1$), `limit` (`1..100`, default `20`).
- **Aturan Response:**
  - `ranking_identity`: `"Digital Popularity / Engagement Ranking (Not Physical Sales)"`
  - `ranking_run`: `{ "period_month", "ranking_status", "ranking_definition": "engagement_based", "weights_used": {"spotify": 0.5, "youtube": 0.5}, "normalization_method": "percentile_rank", "missing_data_policy": "complete_data_default", "calculated_at" }`
  - `main_ranking`: Daftar album dengan data Spotify & YouTube lengkap (`score_type: "COMPLETE"`).
  - `partial_ranking`: Daftar terpisah untuk album yang hanya memiliki satu sumber (`score_type: "PARTIAL_SCORE"`), tidak pernah dicampur ke dalam `main_ranking`.
  - Setiap item menyertakan `rank_position`, `composite_score`, `spotify_percentile`, `youtube_percentile`, serta catatan bahwa metrik YouTube dihitung dari $\Delta$ views antar-snapshot (bukan *cumulative views*).

---

## 3. Endpoint Ditunda — Stage 4 (`DEFERRED`)

- **`GET /api/v1/models/active`** (`DEFERRED`)
- **`POST /api/v1/predictions/sales`** (`DEFERRED`)

---

## 4. Keamanan & Rate Limiting (`RECOMMENDED`)

- **Autentikasi Publik:** Tidak diperlukan pada skala ~100 pengguna (`NOT APPLICABLE` untuk Stage 2).
- **Rate Limiting & CORS:** Batasi per IP (misal 60–120 req/menit) dan batasi CORS hanya untuk domain frontend Next.js.
