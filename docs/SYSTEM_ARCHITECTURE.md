# System Architecture — K-pop Machine Learning

## 1. Prinsip Arsitektur

1. **Staged Architecture (`CONFIRMED`):** Stage 1–2 membangun *Data Foundation* dan *Core Application* (*Album Comparison* & *Top Albums This Month*) tanpa ketergantungan pada model ML. Stage 3 (*ML Research*) membangun pipeline riset; Stage 4 (*ML Integration*) menambahkan jalur *serving* prediksi yang hanya aktif bila ada model yang lolos evaluasi (§7).
2. **Modular Monolith (`RECOMMENDED`):** Satu layanan FastAPI modular dan satu frontend Next.js pada arsitektur PaaS terpisah (`CONFIRMED`), ideal untuk ~100 pengguna awal.
3. **Data Provenance & Policy Compliance:** Setiap data eksternal mencatat asal sumber, waktu pengambilan (`fetched_at`), status kesegaran, dan aturan retensi platform.

---

## 2. Diagram Arsitektur Bertahap

```mermaid
flowchart LR
    subgraph Stage1["Stage 1: Data Foundation (Python Ingestion & Cron)"]
        MB["MusicBrainz API (CC0)"] --> ING["API Clients & Validator"]
        SP["Spotify Web API"] --> ING
        YT["YouTube Data API v3"] --> ING
        ING --> DB[("PostgreSQL\nApplication DB")]
    end

    subgraph Stage2["Stage 2: Core Application (Active)"]
        DB <--> API["FastAPI Backend\n(/albums, /compare, /rankings)"]
        API <--> FE["Next.js + TypeScript\n(Comparison & Monthly Top)"]
    end

    subgraph Stage3_4["Stage 3 & 4: ML Research & Integration (DEFERRED)"]
        RES["Legal Physical Sales Dataset\n(Stage 3 Research Only)"] -.-> ML["Offline ML Pipeline\n(EDA, Train, Temporal Eval)"]
        ML -.-> ART[("Joblib Artifacts\n+ metadata.json")]
        ART -.-> API
    end
```

---

## 3. Rencana Teknis Stage 1 — Data Foundation

### 3.1 API Clients & Responsibilities
- **MusicBrainz Client:** Mengambil metadata kanonis artis, rilis album, dan lagu (`MBID`). Wajib mengirim header `User-Agent` deskriptif dan menerapkan *rate limiter* **maksimal 1 request/detik**.
- **Spotify Client:** Mengelola OAuth 2.0 *Client Credentials Flow* (token cache di memori), mengambil `album.popularity` (0–100) dan `artist.followers.total`. Tidak memanggil endpoint terblokir *Development Mode* (`audio-features`, `recommendations`).
- **YouTube Client:** Mengambil statistik video resmi terkurasi (`album_videos`) via `videos.list` (batch hingga 50 video ID = 1 unit kuota). Menghindari `search.list` untuk pembaruan rutin.

### 3.2 Alur Ingestion, Validasi, & Normalisasi
1. **Extract:** Memanggil API resmi dengan *retry exponential backoff* untuk error transien (`429`, `503`).
2. **Validate (Pydantic):** Memvalidasi tipe data, rentang nilai (`spotify_popularity` 0–100, `view_count >= 0`), dan format tanggal ISO-8601.
3. **Normalize & Entity Resolution:** Memetakan artis/album/video menggunakan ID eksternal (`musicbrainz_id`, `spotify_id`, `youtube_video_id`) melalui `album_videos` untuk mencegah duplikasi.
4. **Load & Provenance:** Menyimpan data ke PostgreSQL bersama `ingestion_runs` (`source_name`, `status`, `records_processed`, `error_summary`).

### 3.3 Refresh Strategy, Retensi YouTube, & Snapshot Bulanan
- **Spotify Snapshots:** Diambil harian (atau terjadwal via Cron) ke `external_platform_metrics` untuk membangun histori *popularity score* secara mandiri (ingat: ini perubahan skor indikator, bukan pertumbuhan streams).
- **YouTube Data Retention (KRITIS — `PENDING` Verifikasi Kepatuhan Final):**
  - Berdasarkan *YouTube API Services Developer Policies*, statistik *Non-Authorized Data* (diambil via API Key publik tanpa OAuth pemilik channel) **tidak boleh disimpan lebih dari 30 hari kalender** tanpa di-*refresh* atau dihapus.
  - **Mekanisme Status Data:** Sistem membedakan status baris data YouTube secara eksplisit:
    - `VALID`: Data aktif dan berumur `< 7 hari` (atau dalam batas kesegaran terjadwal).
    - `STALE`: Data belum diperbarui melewati ambang kesegaran (misal `> 7 hari` akibat kegagalan refresh), tetapi masih `< 30 hari`; UI/API menandai data sebagai *stale* dan mencegah penggunaan tanpa batas.
    - `EXPIRED`: Berumur `>= 30 hari` sejak `fetched_at`; **wajib dihapus otomatis** oleh job retensi agar tidak melanggar batas penyimpanan 30 hari.
    - `UNAVAILABLE`: Video dihapus, di-*private*, atau tidak dikembalikan oleh `videos.list`; status pada `album_videos` diubah menjadi `unavailable` dan API mengembalikan `null` (bukan `0`).
  - **Penanganan Snapshot Bulanan ($\Delta$ Views) Tanpa Menyimpan Data Mentah > 30 Hari:**
    - Untuk ranking `mtd` dan `finalized` pada bulan berjalan ($\le 30$ hari kalender antara snapshot awal periode dan akhir periode, atau batas jendela 30 hari), sistem menghitung $\Delta$ views dari snapshot yang masih berada di dalam jendela valid, lalu menyimpan hasil turunan (`percentile_score`, `rank_position`, `composite_score`) pada `monthly_rankings` yang terikat pada `ranking_runs`, sementara baris mentah YouTube yang kedaluwarsa (`>= 30 hari`) tetap dihapus oleh job retensi.
    - *Catatan Kejujuran:* Desain ini **belum diklaim 100% compliant** sebelum peninjauan final terhadap teks lengkap *YouTube API Services Developer Policies* (`PENDING`).

---

## 4. Rencana Teknis Stage 2 — Core Application (Active)

- **Comparison Service:** Melayani `POST /api/v1/albums/compare` (2–4 album, tanpa duplikasi ID), menyajikan metrik Spotify & YouTube dengan status ketersediaan (`VALID`/`STALE`/`UNAVAILABLE`), *disclaimer*, dan `last_updated_at`.
- **Monthly Ranking Service:** Menghitung dan menyimpan hasil eksekusi pada `ranking_runs` dan `monthly_rankings` menggunakan *Engagement-Based Ranking* (50% Spotify, 50% YouTube, *Percentile Rank*, dan kebijakan *Complete Data Default* vs *Partial Ranking* berlabel `PARTIAL SCORE`).

---

## 5. Stage 3 & 4 — ML Research & Integration
**Status Des 2026:** pipeline ML offline Stage 3 dibangun di `ml/` (paket `kpop_ml`; artefak Joblib lokal berlabel `RESEARCH_ONLY`), tetapi belum pernah dijalankan pada data nyata karena dataset `NO-GO`. Stage 4 mengintegrasikan `kpop_ml.inference` ke backend (§7); tanpa artefak yang sah, fitur prediksi berstatus `UNAVAILABLE`. `model_versions` dan `predictions` tetap tidak dibuat (versi model dibaca dari `metadata.json`; prediksi tidak disimpan).

---

## 6. Implementasi Aktual (Stage 1–2)

```mermaid
flowchart LR
    CRON["Cron (provider PENDING)\n`kpop jobs run <job>`"] --> JOBS["Job runner\n(enabled list + pg advisory lock)"]
    JOBS --> MBP["MusicBrainz pipeline"] & SPP["Spotify snapshot"] & RK["Monthly ranking\n(BLOCKED: PENDING decisions)"]
    JOBS -. BLOCKED .-> YT["YouTube snapshot/retention\n(compliance PENDING)"]
    MBP & SPP --> DB[("PostgreSQL 16")]
    RK --> DB
    DB --> API["FastAPI /api/v1"] --> FE["Next.js: / · /compare · /rankings"]
```

- **Modul backend:** `core/` (config, logging teks/JSON, error domain, rate limiter), `db/` (model 9 entitas, session), `schemas/` (kontrak API + validasi payload eksternal), `integrations/` (MusicBrainz, Spotify, YouTube terisolasi + helper *retry*), `ingestion/` (normalisasi, *entity resolution*, pelacak `ingestion_runs`, pipeline, retensi), `services/` (katalog, ranking engine murni, persistensi ranking), `jobs/` (registry & runner), `api/v1/`, `cli.py`.
- **Partial failure:** tiap *release group*/album diproses dalam transaksi sendiri; run berstatus `partial` bila sebagian gagal, `failed` bila tidak ada yang berhasil. Status run ditulis di transaksi terpisah sehingga tetap tercatat walau data di-*rollback*. `finished_at` memakai jam database.
- **Idempotensi:** *entity resolution* berbasis ID eksternal (tanpa *fuzzy name matching*), upsert snapshot harian, `is_latest` pada `ranking_runs` digantikan saat dihitung ulang.
- **Ranking engine** (`services/ranking_engine.py`): persentil dihitung per sumber atas seluruh album yang memiliki data valid sumber tersebut pada periode itu (`RECOMMENDED`); `COMPLETE` = 0,5·Spotify + 0,5·YouTube; `PARTIAL_SCORE` = 100% sumber yang tersedia; album tanpa data dikeluarkan; posisi memakai *standard competition ranking* per kelompok. Parameter `PENDING` wajib dari konfigurasi.
- **Sinyal YouTube:** Δ views = snapshot terakhir − snapshot pertama video `is_primary` aktif dalam bulan (min. 2 tanggal berbeda; delta negatif dianggap tidak tersedia). Hanya dibaca jika compliance disetujui.
- **Frontend:** client components memanggil API langsung (`NEXT_PUBLIC_API_BASE_URL`); tidak ada cache sisi klien selain data sebelumnya yang dipertahankan selama request baru berjalan.

---

## 7. Implementasi Aktual Stage 4 — ML Integration

```mermaid
flowchart LR
    ART[("Artefak Phase 3\nmodel.joblib + metadata.json\n(di luar Git)")] -- "ML_MODEL_7D_PATH / ML_MODEL_30D_PATH" --> REG["app/ml/registry.py\nload sekali + validasi\n(kpop_ml.inference.load_artifact)"]
    DB[("PostgreSQL\nalbums · artists · sales_observations")] --> SVC["services/prediction.py\n(katalog -> records)"]
    REG --> SVC
    SVC --> FEAT["kpop_ml.inference.prepare_features\n(kode fitur yang sama dengan training)"] --> PRED["kpop_ml.inference.predict"]
    PRED --> API["GET /models/active\nPOST /predictions/sales"] --> FE["Next.js /predictions"]
```

- **Dependensi:** `kpop_ml` dipasang ke virtualenv backend (`pip install -e ../ml`) dan diimpor secara *lazy*. Tanpa paket ini API tetap berjalan; horizon berstatus `ML_RUNTIME_MISSING`.
- **Siklus hidup model:** dimuat saat pertama dibutuhkan, disimpan di `app.state.model_registry`, dipakai ulang oleh setiap request; mengganti artefak memerlukan restart proses.
- **Tanpa penulisan data:** inferensi hanya membaca katalog; data training dan `sales_observations` tidak diubah (diuji).
- **Logging:** penolakan artefak dicatat dengan `horizon` + `code`; kegagalan prediksi dengan `horizon`, `model_version`, dan tipe exception — tanpa path, isi data, atau pesan internal ke klien.
- **Frontend:** halaman `/predictions` memanggil `/models/active` lalu `/predictions/sales`; state loading/empty/error/unavailable/sukses eksplisit dan disclaimer "estimasi model, bukan angka aktual" selalu tampil bersama hasil.
