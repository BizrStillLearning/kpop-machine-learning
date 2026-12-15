# Database Schema — K-pop Machine Learning

Dokumen ini merancang skema **PostgreSQL** (`RECOMMENDED`) sebagai *application database*.

> **Prinsip Pemisahan (`CONFIRMED`):** Database ini hanya menyimpan data aplikasi terstruktur, *snapshot*, dan *provenance*. *Raw datasets* & *processed ML datasets* (Stage 3) serta *model artifacts* (`.joblib`, Stage 4) berada di luar PostgreSQL.
> **Pemisahan Tahap:** 9 entitas di bawah ini merupakan bagian dari rancangan **Stage 1–2**. `model_versions` dan `predictions` **tidak dibuat** pada Stage 4 (lihat §3). Skema diimplementasikan oleh migrasi Alembic `backend/alembic/versions/0001_initial_schema_stage_1.py` (lihat §5 untuk detail implementasi aktual).

---

## 1. Diagram Relasi Entitas (ERD — Stage 1 & Stage 2)

```mermaid
erDiagram
    artists ||--o{ albums : "releases"
    albums ||--o{ songs : "contains"
    albums ||--o{ album_videos : "mapped_to"
    songs ||--o{ album_videos : "linked_video"
    albums ||--o{ external_platform_metrics : "has_metrics"
    album_videos ||--o{ external_platform_metrics : "youtube_video_metrics"
    albums ||--o{ sales_observations : "stage3_research_only"
    ingestion_runs ||--o{ external_platform_metrics : "tracks"
    ingestion_runs ||--o{ sales_observations : "tracks"
    ranking_runs ||--o{ monthly_rankings : "produces"
    albums ||--o{ monthly_rankings : "ranked_in"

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
        varchar musicbrainz_release_group_id UK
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
    }

    album_videos {
        uuid id PK
        uuid album_id FK
        uuid song_id FK
        varchar youtube_video_id UK
        varchar video_role
        boolean is_primary
        varchar availability_status
        timestamptz last_checked_at
        timestamptz created_at
    }

    ingestion_runs {
        uuid id PK
        varchar source_name
        varchar status
        int records_processed
        text error_summary
        timestamptz started_at
        timestamptz finished_at
    }

    external_platform_metrics {
        uuid id PK
        uuid album_id FK
        uuid album_video_id FK
        uuid ingestion_run_id FK
        varchar platform
        date snapshot_date
        varchar data_status
        int spotify_popularity
        bigint spotify_artist_followers
        bigint youtube_view_count
        bigint youtube_like_count
        bigint youtube_comment_count
        timestamptz fetched_at
        timestamptz expires_at
    }

    sales_observations {
        uuid id PK
        uuid album_id FK
        uuid ingestion_run_id FK
        varchar chart_source
        varchar granularity
        date period_start
        date period_end
        bigint sales_count
        boolean is_cumulative
        varchar data_origin
        text license_reference
        timestamptz observed_at
    }

    ranking_runs {
        uuid id PK
        char period_month
        varchar ranking_status
        varchar ranking_definition
        jsonb weights_used
        varchar normalization_method
        varchar missing_data_policy
        varchar config_version
        int total_albums_evaluated
        boolean is_latest
        timestamptz calculated_at
    }

    monthly_rankings {
        uuid id PK
        uuid ranking_run_id FK
        uuid album_id FK
        numeric composite_score
        int rank_position
        varchar score_type
        numeric spotify_percentile
        numeric youtube_percentile
        jsonb effective_weights
        timestamptz created_at
    }
```

---

## 2. Detail 9 Entitas (Stage 1 & Stage 2)

1. **`artists`, `albums`, `songs`:** Metadata kanonis ber-PK `UUID`. `musicbrainz_id`, `spotify_artist_id`, `musicbrainz_release_id`, `spotify_album_id`, dan `spotify_track_id` bersifat `UNIQUE` (nullable bila belum dipetakan).
2. **`album_videos` (`CONFIRMED`):**
   - Memetakan `album_id` ke satu atau lebih `youtube_video_id` (`UNIQUE`).
   - `video_role`: `CHECK (video_role IN ('title_mv', 'performance', 'audio', 'teaser', 'other'))`.
   - `is_primary` (`BOOLEAN`): Menandai video utama perwakilan album (partial unique index `UNIQUE (album_id) WHERE is_primary = TRUE`).
   - `availability_status`: `CHECK (availability_status IN ('active', 'unavailable', 'deleted', 'private'))`.
   - `last_checked_at` (`TIMESTAMPTZ`): Waktu pemeriksaan terakhir ke YouTube API.
3. **`ingestion_runs`:** Mencatat *provenance* setiap job eksekusi (`source_name`, `status`, `records_processed`, `error_summary`, `started_at`, `finished_at`).
4. **`external_platform_metrics`:**
   - `album_id` (`NOT NULL`), `album_video_id` (nullable untuk Spotify; `NOT NULL` untuk YouTube), `ingestion_run_id` (`NOT NULL`).
   - `platform`: `CHECK (platform IN ('spotify', 'youtube'))`.
   - `data_status`: `CHECK (data_status IN ('VALID', 'STALE', 'EXPIRED', 'UNAVAILABLE'))` untuk membedakan kesegaran data secara eksplisit.
   - `expires_at` (`TIMESTAMPTZ`): Wajib diisi untuk `platform = 'youtube'` (`fetched_at + INTERVAL '30 days'`); `NULL` untuk `spotify`.
   - **Unique Constraints:** Partial unique indexes atau `(album_id, platform, COALESCE(album_video_id, '00000000-0000-0000-0000-000000000000'), snapshot_date)` — *detail final constraint masih `PENDING`*.
5. **`sales_observations` (Tidak Aktif di Stage 2 — Disimpan untuk Potensi Riset Stage 3; per Des 2026 tetap kosong karena tidak ada sumber berlisensi, lihat DATA_DOCUMENTATION §7):**
   - `chart_source` (`hanteo` / `circle`), `data_origin`, `license_reference`. Tidak digunakan pada ranking Stage 2 (`CONFIRMED`).
6. **`ranking_runs` (`CONFIRMED`):**
   - Menyimpan metadata setiap eksekusi ranking: `period_month` (`CHAR(7)` `YYYY-MM`), `ranking_status` (`mtd` / `finalized`), `ranking_definition` (`engagement_based`), `weights_used` (`{"spotify": 0.5, "youtube": 0.5}`), `normalization_method` (`percentile_rank`), `missing_data_policy` (`complete_data_default`), `config_version`, `calculated_at`, dan `is_latest`.
7. **`monthly_rankings` (`CONFIRMED`):**
   - Merujuk `ranking_runs(id)` via `ranking_run_id FK` dan `albums(id)` via `album_id FK`.
   - `score_type`: `CHECK (score_type IN ('COMPLETE', 'PARTIAL_SCORE'))` untuk memisahkan *Main Ranking* vs *Partial Ranking*.
   - `rank_position`: Peringkat terpisah di dalam kelompoknya (`COMPLETE` vs `PARTIAL_SCORE`).
   - `UNIQUE (ranking_run_id, album_id)`.

---

## 3. Entitas Ditunda (`DEFERRED`, dievaluasi ulang di Stage 4) & `NOT APPLICABLE`

- **`model_versions` (`DEFERRED`, dievaluasi Stage 4 — tidak dibuat):** versi model dibaca dari `metadata.json` artefak yang dikonfigurasi (`ML_MODEL_*_PATH`) dan divalidasi saat dimuat; satu model aktif per horizon tidak memerlukan tabel.
- **`predictions` (`DEFERRED`, dievaluasi Stage 4 — tidak dibuat):** prediksi dihitung *on demand* dan tidak disimpan; belum ada kebutuhan riwayat prediksi. Bila kelak dibutuhkan (audit/monitoring drift), tambahkan lewat migrasi baru yang *backward-compatible*.
- **Stage 4 membaca** `albums`, `artists`, dan `sales_observations` (sumber riwayat penjualan fitur) **tanpa menulis**. Tidak ada migrasi baru.
- **`users` (`NOT APPLICABLE`):** Tidak diperlukan pada Stage 1–2 (~100 pengguna tanpa login publik).

---

## 4. Pertimbangan Indexing (`RECOMMENDED` — Detail Final `PENDING`)

- `idx_albums_release_date` pada `albums (release_date DESC)`
- `idx_album_videos_primary` pada `album_videos (album_id) WHERE is_primary = TRUE`
- `idx_ext_metrics_lookup` pada `external_platform_metrics (album_id, platform, snapshot_date DESC)`
- `idx_ext_metrics_yt_expiry` pada `external_platform_metrics (expires_at) WHERE platform = 'youtube'`
- `idx_ranking_runs_active` pada `ranking_runs (period_month, ranking_status) WHERE is_latest = TRUE`
- `idx_monthly_rankings_run` pada `monthly_rankings (ranking_run_id, score_type, rank_position ASC)`

---

## 5. Implementasi Aktual — Migrasi `0001` (Stage 1)

| Item | Implementasi | Status |
| :--- | :--- | :--- |
| Entitas | Tepat 9 tabel aktif; `model_versions`/`predictions` **tidak** dibuat | Selesai |
| PK | `UUID` dengan default `gen_random_uuid()` | Selesai |
| `albums.musicbrainz_release_group_id` | **Kolom tambahan** (`VARCHAR(36) UNIQUE`, nullable) — album = MusicBrainz *release group*; `musicbrainz_release_id` menyimpan satu *release* representatif. Disetujui pemilik proyek (Des 2026) untuk deduplikasi stabil | `CONFIRMED` (owner) |
| Nama constraint | Konvensi `pk_/fk_/uq_/ck_/ix_<tabel>_<kolom>`; nama index dokumentasi dipertahankan | Selesai |

### 5.1 Asumsi untuk detail yang sebelumnya `PENDING` (dapat direvisi lewat migrasi baru)
- **Unique `external_platform_metrics`:** dua *partial unique index* — `uq_ext_metrics_spotify_daily (album_id, snapshot_date) WHERE platform='spotify'` dan `uq_ext_metrics_youtube_daily (album_video_id, snapshot_date) WHERE platform='youtube'` (satu snapshot per hari; dasar *idempotent upsert*).
- **Bentuk baris per platform** (`ck_external_platform_metrics_platform_shape`): Spotify ⇒ `album_video_id`, `expires_at`, dan kolom YouTube `NULL`; YouTube ⇒ `album_video_id` & `expires_at` wajib, kolom Spotify `NULL`.
- **Retensi YouTube:** `expires_at > fetched_at AND expires_at <= fetched_at + 30 days`.
- **Konsistensi video–album:** FK komposit `(album_video_id, album_id) → album_videos(id, album_id)`.
- **`songs`:** `UNIQUE (album_id, track_number)`, `track_number` = posisi absolut lintas *medium* (1-based); `is_title_track` nullable (`NULL` = tidak diketahui, tidak ditebak).
- **`ingestion_runs`:** `source_name ∈ {musicbrainz, spotify, youtube}`, `status ∈ {running, succeeded, partial, failed}`, `finished_at` wajib terisi tepat ketika status bukan `running`.
- **`ranking_runs`:** `period_month` regex `YYYY-MM`; `idx_ranking_runs_active` dibuat **UNIQUE** (maks. satu run `is_latest` per bulan & status).
- **`monthly_rankings`:** `ck_monthly_rankings_complete_data_policy` — `COMPLETE` wajib punya kedua persentil; `PARTIAL_SCORE` tepat satu. `rank_position` **tidak** unik (penanganan *ties* masih `PENDING`).
- **`sales_observations`:** `chart_source ∈ {hanteo, circle}`, `period_end >= period_start`, `sales_count >= 0`, `license_reference` wajib; `granularity` tanpa CHECK (nilai belum diputuskan); `ingestion_run_id` nullable. Tidak ada pipeline yang menulis tabel ini (Stage 3).
- **ON DELETE:** metrik/lagu/video ikut terhapus bila album dihapus (`CASCADE`); `monthly_rankings`, `sales_observations`, dan `albums.artist_id` memakai `RESTRICT`.
- **Index tambahan:** `ix_albums_artist_id`, `ix_monthly_rankings_album_id`, `ix_external_platform_metrics_ingestion_run_id`, `ix_ingestion_runs_source_status_finished`.

### 5.2 Verifikasi
- `alembic check` dan test `test_models_match_migration` memastikan model ORM identik dengan migrasi.
- `backend/tests/integration/test_schema.py` menguji PK/FK/unique/check/partial index pada PostgreSQL 16.
- Stage 2 **tidak** menambah migrasi baru.

## 6. Migrasi `0002` — Katalog Grup K-pop (Desember 2026)

**Alasan:** direktori grup membutuhkan atribut grup (nama alternatif, generasi via tahun debut, tipe, status, situs resmi, channel YouTube) dan relasi member yang belum ada di skema `0001`. Tabel `artists` dipakai ulang (grup & member adalah artis); tidak ada tabel duplikat.

**Sifat migrasi:** aditif saja — kolom baru *nullable*, satu tabel baru. Tidak ada kolom/baris lama yang diubah atau dihapus. `downgrade` menghapus hanya objek milik `0002`. Diverifikasi: `upgrade → downgrade 0001 → upgrade` dan `alembic check` bersih.

| Tabel | Kolom baru | Keterangan |
| :--- | :--- | :--- |
| `artists` | `aliases` JSONB, `disambiguation`, `country` CHAR(2), `debut_year` SMALLINT, `ended` BOOL, `group_category` (`boy_group`/`girl_group`/`coed_group`, CHECK), `official_url`, `youtube_channel_id` (CHECK format `UC…`, *index* non-unik karena sub-unit berbagi channel), `image_url`, `catalog_synced_at`, `spotify_synced_at` | Semua dari MusicBrainz kecuali `image_url`/`spotify_synced_at` (Spotify). `NULL` = tidak diketahui |
| `albums` | `barcode` VARCHAR(20) | UPC/EAN rilis representatif MusicBrainz; dipakai hanya untuk mencocokkan `external_ids.upc` Spotify |
| `artist_memberships` (baru) | `group_id`, `member_id` (FK `artists`, CASCADE), `begin`, `end` (tanggal parsial MB), `ended`, `attributes` JSONB, `source`, `synced_at` | CHECK `group_id <> member_id`; index `group_id`, `member_id`. Baris satu grup diganti setiap sinkronisasi grup tersebut (sumber kebenaran: relasi MusicBrainz) |

Generasi **tidak** disimpan: diturunkan dari `debut_year` saat dibaca (Gen 3 = 2012–2017, Gen 4 = 2018–2022, Gen 5 = 2023+; konvensi industri). Statistik YouTube tetap **tidak** disimpan di tabel mana pun.

## 7. Migrasi `0003` — Waktu Sinkron Album

**Alasan:** katalog album membutuhkan *last synced timestamp* per album. `updated_at` berubah pada setiap perubahan apa pun, sehingga tidak dapat dipakai sebagai waktu sinkron sumber. Migrasi ini aditif: satu kolom *nullable* `albums.catalog_synced_at`; tidak ada data yang diubah.

**Relasi katalog (ringkas):**
- `artists` (grup, `artist_type='group'`, `catalog_synced_at` terisi) 1—N `albums` (`albums.artist_id`; hanya rilisan dengan grup sebagai artis utama).
- `albums` 1—N `songs`.
- `artists` (grup) N—N `artists` (member) via `artist_memberships`.
- Sumber dapat ditelusuri: `albums.musicbrainz_release_group_id` / `musicbrainz_release_id` (MusicBrainz), `spotify_album_id` (Spotify), host `cover_image_url` (Cover Art Archive / Spotify CDN).

## 8. Migrasi `0004` — Provenance Metadata

**Alasan (hasil audit metadata, lihat [METADATA.md](METADATA.md)):** `artists.agency_name` hanya menyimpan satu label *recording contract* aktif paling awal. Akibatnya label distribusi asing tampil sebagai "agensi" (misalnya BTS → Def Jam Recordings), dan label sebelumnya tidak bisa dibedakan dari label saat ini. Asal kategori grup dan pembeda judul album yang sama juga tidak tersimpan.

**Sifat migrasi:** aditif saja. Tidak ada kolom atau baris lama yang diubah atau dihapus. `agency_name` tetap ada, tetapi tidak lagi dikirim API.

| Tabel | Kolom baru | Keterangan |
| :--- | :--- | :--- |
| `artist_label_relations` (baru) | `artist_id` (FK `artists`, CASCADE), `label_mbid`, `label_name`, `relation_type`, `begin`, `end` (tanggal parsial MB), `ended`, `source`, `synced_at` | Semua relasi label MusicBrainz, baik saat ini maupun sebelumnya. Index `artist_id`. Baris satu grup diganti setiap sinkronisasi grup tersebut |
| `artists` | `group_category_source` VARCHAR(32) | `musicbrainz_disambiguation` / `musicbrainz_tag` / NULL |
| `albums` | `title_disambiguation` VARCHAR(255) | *Disambiguation* release group MusicBrainz; tidak pernah digabung ke `title` |

## 9. Migrasi `0005` — Chart Apple Music

**Alasan:** chart album Apple Music berupa posisi per storefront per hari. Data ini tidak cocok dengan `external_platform_metrics`, yang mewajibkan `album_id` dan berbentuk metrik per album: entri chart bisa berupa album di luar katalog. Lihat [INTEGRATIONS.md](INTEGRATIONS.md).

**Sifat migrasi:** aditif. Tidak ada baris lama yang diubah. Constraint `ck_ingestion_runs_source_name` diperluas dengan `apple_music`.

| Tabel | Kolom | Keterangan |
| :--- | :--- | :--- |
| `chart_entries` (baru) | `ingestion_run_id` (FK, RESTRICT), `platform` (CHECK `apple_music`), `storefront` (ISO 3166), `chart_type` (`albums`), `chart` (`most-played`), `chart_name`, `snapshot_date`, `position` (≥ 1), `external_album_id`, `title`, `artist_name`, `release_date`, `artwork_url`, `upc`, `album_id` (FK `albums`, SET NULL, hanya via UPC), `fetched_at` | UNIQUE `(platform, storefront, chart_type, chart, snapshot_date, position)`. Index `album_id`, `(storefront, snapshot_date)`. Posisi chart **bukan** jumlah streaming |
| `albums` | `apple_music_album_id` VARCHAR(32) UNIQUE | Diisi hanya bila UPC chart sama persis dengan `albums.barcode` |

