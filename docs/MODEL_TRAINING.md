# Model Training Workflow — K-pop Machine Learning

Dokumen ini menjelaskan alur kerja training offline, penanganan *missing data*, strategi validasi temporal, kandidat algoritma, dan mekanisme *model versioning*.

> **Status (`CONFIRMED`):** **`DEFERRED` (Stage 3–4)**. Berdasarkan strategi *Staged Development* dan hasil audit data, pelatihan model ditunda hingga Stage 3 (*ML Research*) menemukan dataset historis penjualan fisik yang legal, lengkap, dan bebas *data leakage* (lihat [DATA_DOCUMENTATION.md](DATA_DOCUMENTATION.md)).

---

## 1. Alur Kerja Training (*End-to-End Pipeline*)

```mermaid
flowchart TD
    A["Raw Curated Dataset\n(CSV/Parquet)"] --> B["Data Quality & Schema Check"]
    B --> C["Temporal Feature Engineering\n(Strict Cutoff t <= T0)"]
    C --> D["Processed ML Dataset\n(Parquet)"]
    D --> E["Temporal Train / Val / Test Split"]
    E --> F["Sklearn Pipeline\n(Imputation + Encoding + Scaling + Model)"]
    F --> G["Hyperparameter Tuning\n(Time-Series CV)"]
    G --> H["Final Evaluation on Holdout Test"]
    H --> I["Save Artifact (.joblib) + Metadata (.json)"]
    I --> J["Register in PostgreSQL (model_versions)"]
```

---

## 2. Strategi Training & Temporal Validation (`CONFIRMED`)

### Mengapa Random Split Dilarang?
Membagi dataset secara acak (*random train-test split*) pada data rilis album akan menyebabkan **kebocoran masa depan**: model dapat belajar dari tren industri tahun 2025 (ketika rata-rata penjualan K-pop jauh lebih besar) untuk memprediksi album tahun 2020.

### Strategi yang Diterapkan (`RECOMMENDED`)
1. **Temporal Holdout Split:**
   - **Train Set:** Album historis paling awal hingga tahun/kuartal cutoff $T_{\text{train}}$ (misal ~70% rilis tertua).
   - **Validation Set:** Periode menengah setelah $T_{\text{train}}$ hingga $T_{\text{val}}$ (misal ~15% rilis berikutnya) untuk seleksi model & *hyperparameter tuning*.
   - **Test Set:** Periode paling baru setelah $T_{\text{val}}$ (misal ~15% rilis terbaru) sebagai evaluasi akhir yang belum pernah dilihat model.
2. **Expanding Window Cross-Validation:**
   - Untuk tuning hyperparameter di dalam Train+Val, gunakan *expanding window* (melatih pada $t \le t_k$, memvalidasi pada $(t_k, t_{k+1}]$) guna menguji stabilitas performa lintas waktu.

---

## 3. Data Preprocessing & Penanganan Missing Data (`RECOMMENDED`)

- **Numerik:**
  - *Debut artists* yang tidak memiliki `prev_album_sales` tidak boleh diisi `0` secara buta tanpa indikator; gunakan pasangan fitur `is_debut = 1` dan imputasi nilai (misalnya `0` atau median grup debut) yang dipelajari pada *training set*.
  - Fitur numerik lain menggunakan `SimpleImputer(strategy="median")` dengan `add_indicator=True` jika pola kehilangan data informatif.
- **Kategorikal:**
  - `OneHotEncoder(handle_unknown="ignore")` untuk kategori berkardinalitas rendah (tipe album, tipe artis).
  - Untuk kategori berkardinalitas tinggi (seperti agensi), gabungkan kategori langka (*rare category grouping*) menjadi `"Other"` berdasarkan frekuensi di *training set* saja.
- **Outlier:** Tidak menghapus album terlaris (*mega-sellers*) dari *test set* karena mereka bagian nyata dari industri; di *training set*, evaluasi pengaruhnya melalui transformasi target `log1p`.

---

## 4. Baseline & Kandidat Algoritma (`PENDING` Pemilihan Final)

Pemilihan algoritma final **ditunda hingga EDA dan eksperimen awal selesai**. Urutan eksperimen yang direncanakan:

1. **Baseline Model (Wajib sebagai pembanding minimum):**
   - *Naive Heuristic Baseline:* Menggunakan penjualan album sebelumnya dari artis yang sama (atau median tipe artis untuk artis debut).
   - *Linear Baseline:* `Ridge` / `Lasso` Regression pada target `log1p(y)`.
2. **Kandidat Model Non-Linear:**
   - `RandomForestRegressor` (tahan terhadap outlier, minim asumsi distribusi).
   - `HistGradientBoostingRegressor` (bawaan Scikit-learn, mendukung *missing values* secara native dan cepat pada data tabular).
   - `XGBoost` / `LightGBM` (opsional jika *gradient boosting* bawaan Scikit-learn menunjukkan potensi peningkatan dan kompleksitas dependency dapat diterima).

---

## 5. Model Versioning & Reproducibility (`RECOMMENDED`)

Setiap model yang lolos evaluasi disimpan sebagai paket artefak berversi (misal `v1.0.0-7d` dan `v1.0.0-30d`):
- **File Model:** `models/sales_7d/v1.0.0/model.joblib`
- **File Metadata (`metadata.json`):**
  - `model_version`, `target_horizon` (`7d` / `30d`), `target_source` (`hanteo` / `circle`).
  - `training_date_utc`, `dataset_hash_sha256`, `artifact_hash_sha256`.
  - `feature_list`, `library_versions` (`python`, `scikit-learn`, `pandas`, `joblib`).
  - `metrics` (MAE, RMSE, RMSLE, $R^2$ pada Validation dan Test set).
- **Sinkronisasi Database:** Metadata versi dicatat ke tabel `model_versions` di PostgreSQL agar API selalu mengetahui versi aktif (*active model*) yang aman dimuat.

---

> **Catatan Status Implementasi (Desember 2026):** Stage 1–2 telah diimplementasikan tanpa komponen ML apa pun — tidak ada training, artefak `.joblib`, tabel `model_versions`/`predictions`, maupun endpoint prediksi. Dokumen ini tidak berubah dan tetap `DEFERRED` (Stage 3–4).
