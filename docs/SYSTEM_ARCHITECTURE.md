# System Architecture — K-pop Machine Learning

## 1. Prinsip Arsitektur

1. **Pemisahan Tanggung Jawab (*Separation of Concerns*):** Memisahkan *Online Serving* (Frontend + Backend API + Application DB) dari *Offline ML & Data Pipeline* (Raw/Processed Datasets + Training + Model Artifacts).
2. **Modular Monolith untuk Skala Awal (`RECOMMENDED`):** Mengingat target skala awal ~100 pengguna (`CONFIRMED`), arsitektur tidak menggunakan *microservices* yang kompleks agar mudah dipelihara dan dikembangkan sebagai proyek portfolio/open source.
3. **Reproducibility & Traceability:** Setiap prediksi yang disajikan API terikat pada `model_version` tertentu dan dataset yang terdokumentasi.

---

## 2. Diagram Arsitektur Sistem

```mermaid
flowchart LR
    subgraph External["Sumber Data Eksternal"]
        MB["MusicBrainz API (CC0)"]
        SP["Spotify Web API"]
        YT["YouTube Data API v3"]
        CH["Data Penjualan Fisik (Curated / CSV / Licensed)"]
    end

    subgraph Offline["Offline Data & ML Pipeline (Python)"]
        ING["Ingestion & Normalization Scripts"]
        RAW[("Raw Datasets\n(CSV/Parquet)")]
        PROC[("Processed ML Datasets\n(Parquet)")]
        TRN["Training & Evaluation\n(Scikit-learn)"]
        ART[("Model Artifacts\n(Joblib + Metadata JSON)")]
    end

    subgraph Online["Online Serving Layer"]
        DB[("PostgreSQL\nApplication DB")]
        API["FastAPI Backend\n(REST API + Inference)"]
        FE["Next.js Frontend\n(TypeScript + Tailwind)"]
    end

    MB --> ING
    SP --> ING
    YT --> ING
    CH --> ING

    ING --> RAW
    ING --> DB
    RAW --> PROC
    PROC --> TRN
    TRN --> ART
    TRN --> DB

    ART --> API
    DB <--> API
    API <--> FE
```

---

## 3. Komponen Utama

### 3.1 Frontend Layer (`RECOMMENDED`: Next.js + TypeScript + Tailwind CSS)
- Menyajikan antarmuka pengguna untuk 3 fitur MVP: *Album Sales Prediction*, *Album Comparison*, dan *Top Albums This Month*.
- Berkomunikasi exclusively dengan FastAPI Backend melalui REST API (tidak mengakses database atau API eksternal secara langsung, menjaga keamanan *API keys/secrets*).

### 3.2 Backend & Inference Layer (`RECOMMENDED`: Python + FastAPI)
- Menyediakan endpoint REST yang tervalidasi (Pydantic).
- Memuat *model artifact* (`.joblib`) saat startup atau melalui *model registry loader* yang ringan.
- Menjalankan logika agregasi untuk *Album Comparison* dan perhitungan skor *Top Albums This Month* secara transparan.

### 3.3 Application Database (`RECOMMENDED`: PostgreSQL)
- Menyimpan data terstruktur siap-saji (*serving data*): `artists`, `albums`, `songs`, `sales_observations`, `external_platform_metrics`, `predictions`, `model_versions`, dan `monthly_rankings`.
- **Tidak** menyimpan raw JSON dump berukuran besar, dataset training ML, atau file biner model.

### 3.4 Offline Data & ML Layer
- **Raw Datasets:** Salinan mentah hasil ingestion/kurasi dengan *timestamp* dan sumber asal.
- **Processed ML Datasets:** Dataset fitur bersih yang siap dilatih, bebas dari *data leakage*.
- **Model Artifacts:** File `.joblib` beserta file metadata (`.json`) berisi parameter, fitur yang dibutuhkan, metrik evaluasi, dan hash dataset.

---

## 4. Alur Data Utama

### 4.1 Alur Ingestion & Pembaruan Data
1. Skrip ingestion terjadwal atau manual menarik metadata dari MusicBrainz, metrik Spotify (Client Credentials Flow), dan statistik video YouTube (`videos.list`).
2. Data penjualan fisik (Hanteo/Circle) masuk melalui mekanisme kurasi/impor tervalidasi (`PENDING` sumber final) dengan pencatatan sumber dan tanggal observasi.
3. Data disimpan ke `raw/` sebagai arsip historis (kecuali data YouTube yang tunduk pada aturan retensi/refresh 30 hari ToS) dan disinkronkan ke PostgreSQL untuk keperluan aplikasi.

### 4.2 Alur Training & Versioning Model (Offline)
1. Dataset fitur dibangun dari observasi historis dengan *cutoff* waktu $t \le T_0$.
2. Model dilatih dan dievaluasi menggunakan *temporal split*.
3. Jika lolos evaluasi, artefak `.joblib` disimpan ke penyimpanan model dan metadata versinya dicatat ke tabel `model_versions` di PostgreSQL.

### 4.3 Alur Serving Prediksi (Online)
1. Pengguna memilih album atau parameter pra-rilis di Next.js.
2. Next.js memanggil `POST /api/v1/predictions` (atau `GET` untuk album yang sudah ada).
3. FastAPI mengambil fitur pra-rilis dari PostgreSQL, memuat model aktif (horizon 7 hari & 30 hari secara terpisah), menghasilkan prediksi + interval ketidakpastian, mencatat hasil ke tabel `predictions` jika diperlukan, lalu mengembalikan respons JSON.

---

## 5. Keputusan Arsitektur Terbuka (`PENDING`)

- **Mekanisme Scheduler Ingestion:** Apakah menggunakan cron sederhana/GitHub Actions atau task runner ringan di server (`PENDING` hingga infrastruktur hosting ditetapkan).
- **Caching Layer:** Untuk 100 pengguna awal, query PostgreSQL terindeks dan *in-memory/HTTP caching* sederhana kemungkinan sudah cukup tanpa Redis (`RECOMMENDED` menunda Redis hingga terbukti dibutuhkan).
