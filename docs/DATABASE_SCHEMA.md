# Database Schema — K-pop Machine Learning

Dokumen ini merancang skema **PostgreSQL** (`RECOMMENDED`) sebagai *application database* untuk melayani aplikasi web dan API.

> **Prinsip Pemisahan (`CONFIRMED`):** Database ini hanya menyimpan data aplikasi terstruktur. *Raw datasets*, *processed ML datasets*, dan *model artifacts* (`.joblib`) disimpan di luar PostgreSQL (filesystem/object storage) dan hanya direferensikan melalui metadata/path.
> **Status:** Rancangan skema konseptual. Belum ada database atau migration yang dijalankan.

---

## 1. Evaluasi PostgreSQL (`RECOMMENDED`)

- **Kesesuaian:** Sangat sesuai karena data memiliki struktur relasional ketat (Artis → Album → Lagu → Observasi Penjualan & Metrik Eksternal) serta membutuhkan *referential integrity*, *unique constraints*, dan *time-series indexing*.
- **Pertimbangan Alternatif:** SQLite tidak direkomendasikan untuk produksi multi-layanan; NoSQL kurang tepat karena kebutuhan join dan konsistensi agregasi ranking bulanan.

---

## 2. Diagram Relasi Entitas (ERD)

```mermaid
erDiagram
    artists ||--o{ albums : "releases"
    albums ||--o{ songs : "contains"
    albums ||--o{ sales_observations : "has_sales"
    albums ||--o{ external_platform_metrics : "has_metrics"
    albums ||--o{ predictions : "receives"
    albums ||--o{ monthly_rankings : "ranked_in"
    model_versions ||--o{ predictions : "generates"

    artists {
        uuid id PK
        varchar name
        varchar artist_type
        varchar agency_name
        date debut_date
        varchar musicbrainz_id UK
        varchar spotify_artist_id UK
        timestamptz created_at
        timestamptz updated_at
    }

    albums {
        uuid id PK
        uuid artist_id FK
        varchar title
        varchar release_type
        date release_date
        int track_count
        int version_count
        text cover_image_url
        varchar musicbrainz_release_id UK
        varchar spotify_album_id UK
        timestamptz created_at
        timestamptz updated_at
    }

    songs {
        uuid id PK
        uuid album_id FK
        varchar title
        int track_number
        int duration_ms
        boolean is_title_track
        varchar musicbrainz_recording_id
        varchar spotify_track_id UK
        varchar youtube_video_id
    }

    sales_observations {
        uuid id PK
        uuid album_id FK
        varchar chart_source
        varchar granularity
        date period_start
        date period_end
        bigint sales_count
        boolean is_cumulative
        varchar data_origin
        timestamptz observed_at
    }

    external_platform_metrics {
        uuid id PK
        uuid album_id FK
        varchar platform
        date snapshot_date
        int spotify_popularity
        bigint spotify_artist_followers
        bigint youtube_view_count
        bigint youtube_like_count
        bigint youtube_comment_count
        timestamptz fetched_at
        timestamptz expires_at
    }

    model_versions {
        uuid id PK
        varchar version_tag UK
        varchar target_horizon
        varchar target_source
        varchar algorithm_name
        text artifact_path
        char artifact_sha256
        jsonb evaluation_metrics
        boolean is_active
        timestamptz trained_at
    }

    predictions {
        uuid id PK
        uuid album_id FK
        uuid model_version_id FK
        varchar target_horizon
        bigint predicted_sales
        bigint interval_low
        bigint interval_high
        date feature_cutoff_date
        timestamptz created_at
    }

    monthly_rankings {
        uuid id PK
        uuid album_id FK
        char period_month
        varchar ranking_status
        int rank_position
        numeric composite_score
        numeric physical_score
        numeric spotify_score
        numeric youtube_score
        jsonb weights_used
        varchar missing_data_policy
        timestamptz calculated_at
    }
```

---

## 3. Detail Entitas, Tipe Data, & Constraints

### 3.1 `artists` & `albums` & `songs`
- **Primary Keys:** `UUID` (menghindari enumerasi ID sekuensial).
- **Unique Constraints:** `musicbrainz_id`, `spotify_artist_id`, `spotify_album_id`, `spotify_track_id` bersifat unik (mengizinkan `NULL` jika belum dipetakan).
- **Check Constraints:**
  - `albums.release_type IN ('full_album', 'mini_album', 'single_album', 'repackage', 'other')`
  - `albums.track_count > 0`

### 3.2 `sales_observations` (Menggantikan pemisahan ambigu *historical_album_sales*)
Menyimpan seluruh observasi penjualan fisik historis maupun pembaruan terbaru dalam satu struktur *time-series* yang eksplisit:
- `chart_source` (`VARCHAR(32)`): `CHECK (chart_source IN ('hanteo', 'circle'))` — **wajib dipisahkan** agar B2C retail dan B2B shipment tidak tercampur.
- `granularity` (`VARCHAR(16)`): `daily`, `weekly`, `monthly`, `first_week_7d`, `first_month_30d`.
- `sales_count` (`BIGINT`): `CHECK (sales_count >= 0)`.
- `data_origin` (`VARCHAR(64)`): Mencatat asal data (misal `kaggle_<dataset_id>`, `manual_curated`, `official_partner`).
- **Unique Constraint:** `(album_id, chart_source, granularity, period_start, period_end)` untuk mencegah duplikasi entri.

### 3.3 `external_platform_metrics`
Menyimpan *snapshot* metrik Spotify dan YouTube secara berkala:
- `platform` (`VARCHAR(16)`): `CHECK (platform IN ('spotify', 'youtube'))`.
- `expires_at` (`TIMESTAMPTZ`): **Khusus YouTube Data API**, diisi `fetched_at + INTERVAL '30 days'` untuk memastikan kepatuhan otomatis terhadap batas caching 30 hari pada YouTube ToS (data yang kedaluwarsa wajib di-*refresh* atau dibersihkan).
- **Unique Constraint:** `(album_id, platform, snapshot_date)`.

### 3.4 `model_versions` & `predictions`
- `model_versions.target_horizon`: `CHECK (target_horizon IN ('7d', '30d'))`.
- `model_versions.is_active`: Partial unique index `UNIQUE (target_horizon) WHERE is_active = TRUE` menjamin hanya ada **satu model aktif** per horizon (`7d` dan `30d`).
- `predictions.feature_cutoff_date`: Mencatat batas tanggal fitur yang dipakai saat inferensi untuk audit anti-*data leakage*.

### 3.5 `monthly_rankings`
- `period_month`: `CHAR(7)` format `YYYY-MM`.
- `ranking_status`: `CHECK (ranking_status IN ('mtd', 'finalized'))`.
- `weights_used`: `JSONB` menyimpan bobot aktual yang dipakai saat perhitungan agar histori ranking tetap dapat diaudit meski kebijakan bobot berubah di masa depan.
- **Unique Constraint:** `(period_month, ranking_status, album_id)`.

### 3.6 `users` (`NOT APPLICABLE` untuk MVP)
Karena target awal ~100 pengguna tidak membutuhkan login publik dan proyek belum memiliki sistem autentikasi komersial, tabel `users` ditunda (*deferred*) hingga kebutuhan akun pengguna atau panel admin dikonfirmasi (`PENDING`).

---

## 4. Pertimbangan Indexing (`RECOMMENDED`)

- `idx_albums_release_date` pada `albums (release_date DESC)` untuk pencarian rilis terbaru dan filter bulanan.
- `idx_sales_obs_album_source` pada `sales_observations (album_id, chart_source, period_end DESC)` untuk mempercepat fitur *Album Comparison*.
- `idx_ext_metrics_album_platform` pada `external_platform_metrics (album_id, platform, snapshot_date DESC)`.
- `idx_monthly_rankings_lookup` pada `monthly_rankings (period_month, ranking_status, rank_position ASC)` untuk halaman *Top Albums This Month*.

---

## 5. Strategi Pembaruan & Pengelolaan Data Historis

- **Append-Only untuk Observasi Penjualan & Snapshot Spotify:** Data historis penjualan dan snapshot Spotify tidak ditimpa tanpa jejak; koreksi (misal revisi akhir tahun Circle Chart) dicatat dengan `observed_at` terbaru atau penandaan revisi.
- **Refresh/Purge untuk YouTube:** Skrip pemeliharaan berkala memeriksa `expires_at < NOW()` pada baris `platform = 'youtube'` untuk menyegarkan via `videos.list` atau menghapus field yang dibatasi ToS.
