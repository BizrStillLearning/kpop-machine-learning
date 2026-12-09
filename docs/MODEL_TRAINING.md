# Model Training Workflow — K-pop Machine Learning

Dokumen ini menjelaskan alur kerja training offline, penanganan *missing data*, strategi validasi temporal, kandidat algoritma, dan mekanisme *model versioning*.

> **Status (`CONFIRMED`):** **`DEFERRED` (Stage 3–4)** — pipeline Stage 3 tersedia (§6), training **`NO-GO`** karena dataset. Berdasarkan strategi *Staged Development* dan hasil audit data, pelatihan model ditunda hingga Stage 3 (*ML Research*) menemukan dataset historis penjualan fisik yang legal, lengkap, dan bebas *data leakage* (lihat [DATA_DOCUMENTATION.md](DATA_DOCUMENTATION.md)).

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
- **Sinkronisasi Database:** ~~Metadata versi dicatat ke tabel `model_versions`~~ — **Stage 4 (Des 2026):** tidak diimplementasikan. Model aktif ditentukan operator lewat `ML_MODEL_7D_PATH`/`ML_MODEL_30D_PATH`, dan versi dibaca dari `metadata.json` yang divalidasi loader (MODEL_DOCUMENTATION §8.3). Tabel baru belum dibutuhkan karena hanya ada satu model aktif per horizon dan prediksi tidak disimpan.

---

## 6. Implementasi Pipeline Stage 3 (`ml/`, paket `kpop_ml`)

> **Status:** pipeline **diimplementasikan dan diuji**; **belum pernah dijalankan pada data nyata** karena belum ada dataset berlisensi (DATA_DOCUMENTATION §7). Tidak ada artefak model yang dihasilkan.

| Langkah (§1) | Implementasi |
| :--- | :--- |
| Raw dataset + kepatuhan | CSV sesuai kontrak (`ml/README.md`) + **manifest lisensi** (`configs/manifest.template.json`). `load_dataset` menolak lisensi kosong/`unknown`, tanpa `license_reference`, tanpa `approved_for_research=true` + `approved_by`, `target_source` campuran, atau hash SHA-256 CSV yang berbeda dari manifest. |
| Schema & quality check | `validate_frame`: kunci unik, tanggal penuh `YYYY-MM-DD`, tipe album, bilangan bulat ≥ 0; nilai kosong tetap `NaN` (tidak pernah 0); peringatan bila `sales_30d < sales_7d`. |
| Target dari observasi | `kpop-ml build-targets`: hanya jendela tepat `[T0, T0+h-1]` dari **satu** sumber; bulan/minggu kalender ditolak; duplikat yang bertentangan → error. |
| Temporal feature engineering | `features.build_features` (aturan cutoff di MODEL_DOCUMENTATION §7.1); diuji dengan *property test* bahwa perubahan data pada/ setelah $T_0$ tidak mengubah fitur sebelumnya. |
| EDA | `kpop-ml profile`: cakupan, missing per kolom, distribusi target (kuantil, *skew* mentah vs `log1p`), outlier IQR pada skala log, konsentrasi artis, korelasi Spearman fitur–target. |
| Temporal split | 70/15/15 berdasarkan **tanggal rilis** (tanggal yang sama tidak terpecah) + **embargo**: baris train/val yang jendela targetnya belum selesai sebelum awal periode berikutnya dibuang. |
| Tuning | *Expanding-window CV* (default 3 fold) di dalam train; grid kecil per kandidat (`configs/experiment.default.json`). |
| Kandidat | Heuristic baseline (penjualan album sebelumnya → median debut per tipe), `Ridge`, `RandomForestRegressor`, `HistGradientBoostingRegressor` — semua pada `log1p(y)`, preprocessing di dalam `Pipeline`. XGBoost/LightGBM tidak ditambahkan (belum ada bukti kebutuhan). |
| Seleksi | RMSLE validasi terendah; **Occam**: model paling sederhana dalam toleransi 2% dipilih. |
| Evaluasi akhir | Satu kali *refit* pada train+val (ber-embargo), satu kali evaluasi pada test. |
| Artefak | `ml/artifacts/sales_<h>/<run_id>/model.joblib` + `metadata.json` (status `RESEARCH_ONLY`, hash dataset & artefak, manifest lisensi, fitur, config, versi library, split, metrik semua model, *promotion gate*, residual quantile). |

### 6.1 Ambang minimum (`RECOMMENDED`, belum dikonfirmasi pemilik)
`min_rows_per_horizon = 300`, `min_eval_rows = 30` per periode validasi/test. Di bawah ambang, run dicatat `INSUFFICIENT_DATA` dan **tidak ada model yang dilatih**.

### 6.2 Penyimpanan artefak & reproduktibilitas
- Artefak dan dataset **tidak masuk Git** (`ml/artifacts/`, `data/`, `*.joblib` di `.gitignore`). Penyimpanan jangka panjang (object storage / Git LFS / registry) **`PENDING`** dan diputuskan di Stage 4.
- Reproduksi: dataset + manifest yang sama, config yang sama, seed tetap (`42`) → metrik identik (diuji). Versi pustaka terpasang: Python 3.13, scikit-learn 1.9.1, pandas 3.1.2, numpy 2.5.5, joblib 1.6.0.
- Perintah: lihat `ml/README.md` dan [DEVELOPMENT_GUIDE.md](DEVELOPMENT_GUIDE.md) §7.

> **Catatan (Stage 4):** artefak kini mencatat `feature_schema_version` (sejak `kpop_ml` 0.4.0) agar loader dapat menolak artefak dengan skema fitur berbeda. Integrasi aplikasi: MODEL_DOCUMENTATION §8. Tidak ada tabel `model_versions`. Belum ada artefak yang dihasilkan.
