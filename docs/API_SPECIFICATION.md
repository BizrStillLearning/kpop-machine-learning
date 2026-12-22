# API Specification — K-pop Machine Learning

Dokumen ini merancang kontrak REST API untuk backend **FastAPI** (`RECOMMENDED`). Seluruh endpoint menggunakan prefix `/api/v1` dan format JSON.

> **Status:** Rancangan kontrak API (`RECOMMENDED` untuk detail skema JSON; method & path utama Stage 2 `CONFIRMED`). Endpoint prediksi ML **diimplementasikan pada Stage 4** (§6); prediksi hanya dilayani bila ada model yang lolos *promotion gate* dan dikonfigurasi — per Desember 2026 belum ada, sehingga statusnya `UNAVAILABLE`.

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

## 3. Endpoint Stage 4 — ML Integration

- **`GET /api/v1/models/active`** — diimplementasikan (detail §6.1).
- **`POST /api/v1/predictions/sales`** — diimplementasikan (detail §6.2).

---

## 4. Keamanan & Rate Limiting (`RECOMMENDED`)

- **Autentikasi Publik:** Tidak diperlukan pada skala ~100 pengguna (`NOT APPLICABLE` untuk Stage 2).
- **Rate Limiting & CORS:** Batasi per IP (misal 60–120 req/menit) dan batasi CORS hanya untuk domain frontend Next.js.
  - *Implementasi:* limiter in-memory per proses (`RATE_LIMIT_PER_MINUTE`, default 120; `/health` dikecualikan) dan CORS dari `ALLOWED_ORIGINS` (method `GET`, `POST`).

---

## 5. Implementasi Aktual (Stage 1–2) — `backend/app/api/v1/`

Seluruh endpoint aktif di bawah ini **sudah diimplementasikan dan diuji** (`backend/tests/integration/test_api.py`). OpenAPI otomatis tersedia di `/docs`.

| Endpoint | Status | Catatan implementasi |
| :--- | :--- | :--- |
| `GET /api/v1/health` | Selesai | `200` bila DB terhubung, `503` (`status: "degraded"`) bila tidak; menyertakan `last_successful_ingestion_at` (run `succeeded`/`partial`) dan `integrations` (`youtube: DISABLED_PENDING_COMPLIANCE`). |
| `GET /api/v1/albums` | Selesai | Pencarian *case-insensitive* pada judul **atau** nama artis (wildcard `%`/`_` di-*escape*); `sort_by=spotify_popularity` memakai snapshot Spotify terbaru, `NULL` selalu di akhir. Item menyertakan `spotify_popularity` (nullable). |
| `GET /api/v1/albums/{id}` | Selesai | Detail + `songs`, `album_videos`, `source_ids`, `spotify_metrics`, `youtube_metrics`. |
| `POST /api/v1/albums/compare` | Selesai | Body `extra="forbid"`; urutan respons = urutan request; tanpa `songs`. |
| `GET /api/v1/rankings/monthly` | Selesai (data bergantung ketersediaan) | Lihat §5.3. |
| `/models/active`, `/predictions/sales` | Selesai (Stage 4); fitur `UNAVAILABLE` tanpa model | Lihat §6. |

### 5.1 Format error (semua endpoint)
`{"error": {"code", "message", "details"}}` dengan kode: `VALIDATION_ERROR` (422; `details` = daftar `{loc, message, type}`), `NOT_FOUND` (404), `RATE_LIMITED` (429), `INTERNAL_ERROR` (500; pesan generik, tanpa detail internal), serta Stage 4: `MODEL_UNAVAILABLE` (503) dan `PREDICTION_FAILED` (500, pesan generik). Setiap respons membawa header `X-Request-ID`.

### 5.2 Detail yang sebelumnya `PENDING` — diputuskan secara teknis (`RECOMMENDED`)
- **Album tidak ditemukan pada compare:** `404` dengan `details.missing_album_ids` berisi **semua** ID yang tidak ada.
- **Blok metrik:** `spotify_metrics` = `{source, popularity, artist_followers, data_status, snapshot_date, last_updated_at, disclaimer}`; snapshot `VALID` yang lebih tua dari 7 hari dilaporkan `STALE` saat dibaca. `youtube_metrics` = `{source, integration_status, youtube_video_id, view_count, like_count, comment_count, data_status, last_updated_at, disclaimer, note}`; selama integrasi dinonaktifkan semua nilai `null` + `data_status: "UNAVAILABLE"`.

### 5.3 `GET /api/v1/rankings/monthly`
- Mengembalikan `200` walau belum ada run: `ranking_run: null`, daftar kosong, dan blok tambahan **`availability`** `{youtube_integration, ranking_engine: READY|BLOCKED_PENDING_DECISIONS, pending_decisions[], notes[]}` serta **`methodology`** (bobot, normalisasi, kebijakan data hilang, sumber).
- Tanpa `status`, run `finalized` diprioritaskan di atas `mtd` untuk bulan yang sama.
- `partial_ranking` hanya dikirim bila `include_partial=true` (selain itu `null`); paginasi `page`/`limit` berlaku untuk daftar yang diminta.
- Setiap item: `rank_position`, `score_type`, `composite_score`, `spotify_percentile`, `youtube_percentile`, `effective_weights`, `available_sources`, `album` (ringkasan).
- **`availability.data_readiness`** (Des 2026) berisi hitungan langsung dari database untuk periode yang diminta, supaya UI bisa menjelaskan *mengapa* ranking kosong:
  - Hitungan album: `albums_total`, `albums_spotify_linked`, `albums_with_valid_spotify` (popularity `VALID` dalam periode), `albums_with_youtube_metrics`, `albums_with_both_sources`, `albums_with_one_source`, `albums_with_primary_video`.
  - Status ranking: `ranking_runs_total`, `latest_available_period` (bulan terakhir yang punya run).
  - Status integrasi: `spotify_configured` (hanya boolean, tanpa nilai credential), `last_spotify_snapshot_at`, `scheduler_job_enabled`.
  - `blocking_reasons[]` berisi kode berikut:

    | Kode | Arti |
    | :--- | :--- |
    | `RANKING_DECISIONS_PENDING` | Masih ada keputusan metodologi yang PENDING |
    | `SCHEDULER_JOB_DISABLED` | Job `monthly_ranking` tidak ada di `SCHEDULER_ENABLED_JOBS` |
    | `SPOTIFY_NOT_CONFIGURED` | Credential Spotify belum dikonfigurasi |
    | `NO_VALID_SPOTIFY_METRICS` | Tidak ada metrik Spotify valid dalam periode |
    | `YOUTUBE_PENDING_COMPLIANCE` | Integrasi YouTube dinonaktifkan sampai tinjauan kepatuhan selesai |
    | `NO_COMPLETE_DATA` | Tidak ada album dengan data Spotify dan YouTube yang lengkap |
    | `NOT_CALCULATED` | Belum ada ranking run untuk periode ini |

---

## 6. Implementasi Stage 4 — Prediksi Penjualan (`backend/app/api/v1/predictions.py`)

Endpoint Stage 2 **tidak diubah**. Model dimuat sekali per proses (lazy, *thread-safe*) dari direktori artefak yang dikonfigurasi (`ML_MODEL_7D_PATH`, `ML_MODEL_30D_PATH`); prediksi dihitung *on demand* dan **tidak disimpan** (tidak ada tabel `predictions`).

### 6.1 `GET /api/v1/models/active`
Selalu `200`. Body:
- `feature_status`: `AVAILABLE` (kedua horizon) | `PARTIAL` (satu horizon) | `UNAVAILABLE`.
- `models[]` per horizon (`7d`, `30d`): `status` (`AVAILABLE`/`UNAVAILABLE`), `reason_code`, `message`, `model_version`, `artifact_label` (`RESEARCH_ONLY`), `algorithm`, `trained_at`, `loaded_at`, `target_source`, `target_definition`, `dataset {name, version, license}`, `test_period {start, end}`, `test_metrics {n, mae, rmse, r2, rmsle, r2_log, mape, mdape}` (MAPE/MdAPE berupa fraksi), `residual_log_quantiles`.
- `disclaimer`, `limitations[]`, `checked_at`.

`reason_code` saat `UNAVAILABLE`: `NOT_CONFIGURED`, `ML_RUNTIME_MISSING`, `ARTIFACT_NOT_FOUND`, `METADATA_INVALID`, `NOT_TRAINED`, `HORIZON_MISMATCH`, `FEATURE_SCHEMA_MISMATCH`, `PROMOTION_GATE_NOT_PASSED`, `LIBRARY_VERSION_MISMATCH`, `CHECKSUM_MISMATCH`, `LOAD_FAILED`. Pesan tidak pernah memuat path file.

### 6.2 `POST /api/v1/predictions/sales`
- **Request** (`extra="forbid"`): `{"album_id": "<uuid>", "horizons": ["7d", "30d"]}`; `horizons` opsional (default keduanya), minimal 1, tanpa duplikat, nilai hanya `7d`/`30d`.
- **Urutan penanganan & status HTTP:**

| Kondisi | HTTP | `error.code` / status hasil |
| :--- | :--- | :--- |
| Body tidak valid (UUID salah, horizon tidak dikenal/duplikat, field asing) | 422 | `VALIDATION_ERROR` |
| Album tidak ada | 404 | `NOT_FOUND` |
| Tidak ada model untuk **semua** horizon yang diminta | 503 | `MODEL_UNAVAILABLE` (`details.models[]` berisi `reason_code` per horizon) |
| Model gagal menghasilkan angka | 500 | `PREDICTION_FAILED` (pesan generik; detail hanya di log) |
| Selain itu | 200 | per horizon: `OK`, `MODEL_UNAVAILABLE`, atau `INSUFFICIENT_DATA` |

- **Response 200:** `album {id, title, artist, release_type, release_date}`, `predicted_at` (UTC), `results[]`, `disclaimer`, `limitations[]`. Setiap hasil: `horizon`, `status`, `target_window {start, end}` (= $[T_0, T_0+h-1]$), `estimated_sales` (bilangan bulat, `null` bila bukan `OK`), `estimate_range {lower, upper, method}` (p10–p90 residual log validasi), `model_version`, `target_source`, `reason_code`, `message`, `missing_inputs[]`, `missing_optional_inputs[]`, `inputs` (nilai fitur yang diterima model; `null` = tidak diketahui).
- **`INSUFFICIENT_DATA`** (data tidak pernah dikarang): `RELEASE_DATE_MISSING`, `ALBUM_TYPE_MISSING`, `SALES_HISTORY_MISSING` (artis punya rilis sebelumnya tetapi tidak ada `sales_observations` dari sumber target model untuk rilis-rilis tersebut), `SALES_HISTORY_CONFLICT`.
- **Input opsional** yang kosong (`track_count`, `artist_type`, `artist_debut_date`) tidak menghentikan prediksi — pipeline mengimputasinya persis seperti saat training — tetapi dilaporkan di `missing_optional_inputs`.

## 7. Katalog Grup K-pop & Integrasi (Desember 2026)

Format respons & error sama dengan endpoint lain (`{"error":{"code","message","details"}}`). Album grup memakai endpoint yang sudah ada: `GET /api/v1/albums?artist_id=<group_id>` (tidak ada endpoint duplikat).

| Endpoint | Keterangan |
| :--- | :--- |
| `GET /api/v1/groups` | `search` (nama + nama alternatif), `generation` (`gen3`/`gen4`/`gen5`), `group_category` (`boy_group`/`girl_group`/`coed_group`), `status` (`disbanded`/`no_end_recorded`/`unknown`; `active` ditolak 422 karena MusicBrainz tidak mencatat aktivitas/hiatus), `sort_by` (`name`/`debut_year`), `order`, `page`, `limit` (≤ 100). Respons berpaginasi + `generation_note`, `source_note`, `metadata_note`. Item: `current_labels[]` (label *recording contract* aktif, **bukan** agensi; menggantikan `agency_name`), `provenance` per field (`SOURCE_REPORTED`/`INFERRED`/`MISSING`). Lihat [METADATA.md](METADATA.md) |
| `GET /api/v1/groups/{id}` | Detail: member (`current`/`former`, nama sesuai MusicBrainz), `label_relations[]` (nama, MBID & URL label, `relation_type`, `begin`/`end`, `relation_status` `current`/`former`), `spotify` (ID, URL, gambar, waktu sinkron), `youtube` (channel dari relasi URL MusicBrainz, `verification: MUSICBRAINZ_LINKED`), `sources` (MusicBrainz, situs resmi, `catalog_synced_at`), `updated_at`. 404 `NOT_FOUND` |
| `GET /api/v1/groups/{id}/youtube` | Video terbaru channel tertaut, diambil **live** (tidak disimpan, tanpa skor/ranking). `status`: `DISABLED_PENDING_COMPLIANCE` (default), `NOT_CONFIGURED`, `NO_CHANNEL`, `CHANNEL_NOT_FOUND`, `QUOTA_EXCEEDED`, `UNAVAILABLE`, `OK` |
| `GET /api/v1/integrations/status` | Status MusicBrainz/Spotify/YouTube/Apple Music (`spotify`: `MISSING`/`INVALID`/`UNVERIFIED`/`CONFIGURED` — `CONFIGURED` hanya bila pernah ada run Spotify yang berhasil, `INVALID` bila secret sama dengan Client ID; `apple_music`: `CONFIGURED`/`NOT_CONFIGURED`; hanya boolean & status — **tidak pernah** nilai *credential*), sinkron terakhir, kuota YouTube, cakupan katalog, daftar `PENDING` |
| `POST /api/v1/sync/jobs/{name}` | `202` + job berjalan di latar. `Authorization: Bearer <SYNC_API_TOKEN>` (dibandingkan *constant-time*). `503` bila token belum diset, `401` token salah, `404` job tidak diizinkan. Diizinkan: `catalog_sync`, `spotify_catalog_sync`, `musicbrainz_sync`, `spotify_snapshot`; tetap tunduk pada `SCHEDULER_ENABLED_JOBS` & *advisory lock* |

### 7.1 Tambahan Katalog Album (Desember 2026)
- `GET /api/v1/albums` — parameter baru:
  - `release_type` (`album`/`ep`/`single`/`other`; nilai lain menghasilkan 422).
  - `artist` (substring nama grup/artis).
- Field baru setiap item list:
  - `artist.artist_type`
  - `cover_image_source` (`cover_art_archive`/`spotify`/`other`/null)
  - `spotify_url`
  - `musicbrainz_url`
  - `catalog_synced_at`
- `GET /albums/{id}` dan `POST /albums/compare` hanya mendapat `artist.artist_type`. Sumber datanya sudah ada di `source_ids`.
- `GET /api/v1/groups` — parameter baru:
  - `has_albums` (bool).
  - `spotify_linked` (bool). `spotify_linked=false` adalah daftar grup yang belum tertaut ke Spotify.
- `GET /api/v1/groups` — field baru `latest_album_cover_url`: artwork album terbaru milik grup itu sendiri (null bila tidak ada). Dipakai sebagai cover kartu grup.
- Album (list, detail, compare) — field baru `title_disambiguation`: *disambiguation* release group MusicBrainz (mis. `Japanese version`), terpisah dari judul resmi.
