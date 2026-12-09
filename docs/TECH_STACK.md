# Technology Stack Evaluation — K-pop Machine Learning

Dokumen ini mengevaluasi usulan *technology stack* awal beserta *trade-off* untuk memastikan kesesuaian dengan tujuan portfolio, penelitian, skalabilitas ~100 pengguna, dan kesiapan open source.

---

## 1. Ringkasan Status Teknologi

| Kategori | Teknologi | Tahap | Status | Alasan Utama |
| :--- | :--- | :--- | :--- | :--- |
| **Frontend** | Next.js, TypeScript, Tailwind CSS | Stage 2 | `RECOMMENDED` | Standar industri, SSR/SEO baik, *type-safety* kuat |
| **Backend** | Python, FastAPI | Stage 1–2 | `RECOMMENDED` | Ekosistem satu bahasa dengan data/ML, performa tinggi, auto-docs OpenAPI |
| **Machine Learning** | Python, Pandas, NumPy, Scikit-learn | Stage 3 (riset `ml/`) & Stage 4 (inferensi di backend) | `RECOMMENDED` | Matang untuk data tabular, mudah diaudit, minim *over-engineering* |
| **Database** | PostgreSQL | Stage 1–2 | `RECOMMENDED` | Relasional kuat, integritas data tinggi, mendukung time-series dasar |
| **Model Storage** | Joblib | Stage 3–4 | `RECOMMENDED` | Standar serialisasi Scikit-learn, ringan untuk integrasi masa depan |
| **Dataset Storage** | CSV dan/atau Parquet | Stage 1 & Stage 3 | `RECOMMENDED` | CSV untuk transparansi/inspeksi manusia; Parquet untuk efisiensi skema & tipe data |

---

## 2. Evaluasi Detail per Layer

### 2.1 Frontend: Next.js + TypeScript + Tailwind CSS (`RECOMMENDED`)
- **Kesesuaian:** Sangat sesuai untuk portfolio full-stack modern. TypeScript mencegah bug struktur data saat mengonsumsi respons API prediksi dan perbandingan album.
- **Trade-off:**
  - *Pro:* Ekosistem luas, dukungan SSR/SSG untuk halaman ranking dan perbandingan publik, Tailwind mempercepat pembuatan UI responsif.
  - *Kontra:* Kompleksitas App Router vs Pages Router dan manajemen state sisi klien perlu dijaga tetap sederhana agar tidak *over-engineered* untuk 3 fitur MVP.
- **Alternatif:** Vite + React SPA (lebih sederhana namun kurang optimal untuk SEO halaman publik) atau Streamlit (cepat untuk prototipe ML, namun kurang kuat untuk portfolio full-stack modern).

### 2.2 Backend: Python + FastAPI (`RECOMMENDED`)
- **Kesesuaian:** Memungkinkan *sharing* tipe data/skema dan logika preprocessing antara pipeline ML (Python) dan API serving tanpa jembatan antar-bahasa (seperti Node.js memanggil skrip Python via subprocess).
- **Trade-off:**
  - *Pro:* Validasi otomatis dengan Pydantic, dokumentasi Swagger/OpenAPI otomatis, dukungan async I/O untuk memanggil API eksternal (Spotify/YouTube/MusicBrainz).
  - *Kontra:* Python memiliki keterbatasan *concurrency* CPU-bound (GIL), namun untuk inferensi model tabular ringan pada ~100 pengguna hal ini tidak menjadi hambatan.
- **Alternatif:** Django REST Framework (terlalu berat jika tidak memakai Django Admin/ORM penuh) atau Next.js API Routes (tidak cocok untuk menjalankan model Scikit-learn secara native).

### 2.3 Machine Learning: Python + Pandas + NumPy + Scikit-learn (`RECOMMENDED`)
- **Kesesuaian:** Dataset penjualan album K-pop berbentuk **tabular** berukuran kecil hingga menengah (ratusan hingga ribuan baris rilis album). Scikit-learn sangat ideal untuk membangun baseline linear hingga *gradient boosting* dengan `Pipeline` dan `ColumnTransformer` yang rapi.
- **Trade-off:**
  - *Pro:* Mengurangi risiko *data leakage* melalui `Pipeline`, mudah direproduksi, ringan saat inferensi.
  - *Kontra:* Jika nanti membutuhkan algoritma *gradient boosting* lanjutan (seperti LightGBM atau XGBoost), perlu tambahan library di luar Scikit-learn murni (evaluasi dilakukan setelah EDA — `PENDING`).
- **Catatan:** Deep Learning (PyTorch/TensorFlow) dinilai **tidak tepat** (`NOT APPLICABLE` untuk MVP) karena ukuran dataset tabular tidak mencukupi dan rentan *overfitting*.

### 2.4 Database: PostgreSQL (`RECOMMENDED`)
- **Kesesuaian:** Data K-pop memiliki relasi jelas (Artist → Album → Songs → Observations → Rankings) yang membutuhkan *foreign keys*, *unique constraints*, dan *check constraints* untuk menjaga keandalan data.
- **Trade-off:**
  - *Pro:* ACID compliance, tipe data kaya (`DATE`, `NUMERIC`, `JSONB` untuk metadata fleksibel), dan performa query analitik/ranking yang baik.
  - *Kontra:* Memerlukan manajemen migrasi skema (misalnya Alembic).
- **Alternatif:** SQLite (terlalu terbatas untuk konkurensi tulis dan deployment multi-layanan di masa depan) atau NoSQL/MongoDB (lemah dalam integritas relasional dan agregasi ranking).

### 2.7 Lisensi Repositori: MIT License (`CONFIRMED` untuk Source Code)
- **Keputusan:** Repositori menggunakan **MIT License** untuk seluruh *source code* asli milik proyek.
- **Batasan Hukum Penting (`CONFIRMED`):**
  - Lisensi MIT **hanya berlaku untuk source code proyek** dan **tidak** memberikan hak redistribusi atas data, metadata, atau konten milik pihak ketiga (Spotify Web API, YouTube Data API, MusicBrainz CC0/CC-BY-NC-SA, maupun chart penjualan fisik).
  - **Dilarang keras** memasukkan dataset pihak ketiga ke dalam repositori publik di bawah lisensi MIT.

### 2.5 Model Storage: Joblib (`RECOMMENDED`)
- **Kesesuaian:** Cocok untuk menyimpan objek `sklearn.pipeline.Pipeline` berukuran kecil-menengah bersama file pendamping `metadata.json`.
- **Trade-off:**
  - *Pro:* Tidak memerlukan server MLflow/registry berat pada fase awal.
  - *Kontra:* File `.joblib` (berbasis pickle) **terikat pada versi Python dan Scikit-learn** serta tidak boleh dimuat dari sumber yang tidak tepercaya karena risiko keamanan eksekusi kode.
- **Mitigasi:** Pin versi library secara ketat dan simpan checksum SHA-256 artefak. *Implementasi Stage 4:* checksum & versi scikit-learn disimpan di `metadata.json` dan diverifikasi loader; tabel `model_versions` tidak dibuat.

### 2.6 Dataset Storage: CSV dan/atau Parquet (`RECOMMENDED`)
- **Strategi Hibrid yang Disarankan:**
  - **CSV** untuk dataset mentah hasil kurasi manual atau ekspor yang perlu mudah diperiksa manusia dan kompatibel dengan Git/diff.
  - **Parquet** untuk *processed ML datasets* karena mempertahankan tipe data (tanggal, float, kategori) secara presisi dan lebih cepat dibaca Pandas.

---

## 3. Versi Aktual Terpasang (Stage 1–2)

| Layer | Paket (versi) | Alasan |
| :--- | :--- | :--- |
| Backend | Python 3.11+ (diuji 3.13), FastAPI 0.166, Uvicorn 0.56, SQLAlchemy 2.1, Alembic 1.20, psycopg 3.3, Pydantic 2.14, pydantic-settings 2.16, httpx 0.29 | Sesuai §2.2/§2.4; httpx untuk adapter API eksternal dengan *mock transport* saat test |
| Backend dev | pytest 9, ruff 0.17, mypy 2.4 | Standar DEVELOPMENT_GUIDE §3 |
| Database | PostgreSQL 16 (Docker lokal, port host 5433) | Sesuai §2.4 |
| Frontend | Next.js 16.5 (App Router), React 19.3, TypeScript 5.9 (`strict`), Tailwind CSS 4.3 | Sesuai §2.1; TypeScript 5.9 dipilih karena `eslint-config-next` mensyaratkan `< 6.1` |
| Frontend dev | Vitest 5, Testing Library (React 16, user-event 14, jest-dom 8), jsdom 31, ESLint 10 + `eslint-config-next`, Prettier 3 | Unit/komponen test tanpa browser |

**Tidak dipakai di Stage 1–2:** Pandas, NumPy, Scikit-learn & Joblib (baru dipakai backend sejak Stage 4, §3.2). Tidak ada library chart: grafik perbandingan memakai bar CSS sederhana.

### 3.1 Stage 3 — `ml/` (virtualenv terpisah)

| Paket | Versi terpasang | Alasan |
| :--- | :--- | :--- |
| scikit-learn | 1.9.1 | Ridge, RandomForest, HistGradientBoosting, Pipeline/ColumnTransformer (sesuai §2.3) |
| pandas / numpy | 3.1.2 / 2.5.5 | Validasi & feature engineering tabular |
| joblib | 1.6.0 | Serialisasi artefak model |
| pytest, ruff, mypy, pandas-stubs | 9.2 / 0.17 / 2.4 | Kualitas kode |

Dataset memakai CSV (transparan, mudah di-hash); Parquet belum diperlukan. XGBoost/LightGBM tidak dipasang.

### 3.2 Stage 4 — runtime inferensi di backend

| Paket | Versi | Catatan |
| :--- | :--- | :--- |
| `kpop-ml` (lokal, `pip install -e ../ml`) | 0.4.0 | Membawa scikit-learn 1.9.1, pandas 3.1.2, numpy 2.5.5, joblib 1.6.0. Opsional: tanpa paket ini backend berjalan dengan prediksi `ML_RUNTIME_MISSING`. Versi scikit-learn harus sama persis dengan versi training artefak. |

Tidak ada dependency frontend baru (tanpa library chart/UI tambahan).
