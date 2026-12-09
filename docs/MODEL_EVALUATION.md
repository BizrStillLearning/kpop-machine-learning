# Model Evaluation — K-pop Machine Learning

> **Status (`CONFIRMED`):** Kerangka evaluasi ini berlaku saat tahap *ML Research* (Stage 3) dan menjadi syarat *promotion gate* sebelum *ML Integration* (Stage 4). **Per Desember 2026 belum ada hasil evaluasi** (dataset `NO-GO`); gate diterapkan oleh loader Stage 4 (§7).

Dokumen ini menetapkan kerangka evaluasi objektif untuk model prediksi penjualan album fisik 7 hari dan 30 hari, termasuk metrik, analisis error, dan kriteria kelayakan sebelum model boleh disajikan di aplikasi.

---

## 1. Metrik Evaluasi Utama (`RECOMMENDED`)

Karena penjualan album fisik memiliki rentang sangat lebar (dari ribuan hingga jutaan kopi) dan distribusi *right-skewed*, penggunaan satu metrik saja dapat menyesatkan. Evaluasi dilakukan pada **skala asli** dan **skala logaritmik** secara terpisah untuk horizon 7 hari dan 30 hari.

| Metrik | Skala | Tujuan Pengukuran | Kelebihan & Catatan |
| :--- | :--- | :--- | :--- |
| **RMSLE** (*Root Mean Squared Logarithmic Error*) | Log | Mengukur error proporsional/relatif di seluruh rentang penjualan | Ideal untuk target *skewed*; penalti lebih seimbang antara grup kecil dan besar |
| **MAE** (*Mean Absolute Error*) | Asli (kopi) | Rata-rata selisih absolut dalam satuan album fisik | Mudah dipahami pengguna non-teknis; lebih tahan terhadap *outlier* ekstrem dibanding RMSE |
| **RMSE** (*Root Mean Squared Error*) | Asli (kopi) | Mengukur sensitivitas terhadap kesalahan prediksi besar | Cenderung didominasi oleh kesalahan pada album jutaan kopi |
| **MAPE / MdAPE** (*Median Absolute Percentage Error*) | Persentase | Persentase selisih relatif | Gunakan **MdAPE** bersama MAPE karena MAPE meledak pada penjualan sangat kecil |
| **$R^2$ (Coefficient of Determination)** | Asli & Log | Proporsi varians yang dijelaskan model | Laporkan pada skala log dan asli untuk transparansi penuh |

---

## 2. Perbandingan Terhadap Baseline (`CONFIRMED` Prinsip)

Model ML yang lebih kompleks (misalnya *Gradient Boosting*) **hanya layak digunakan** jika secara konsisten mengalahkan kedua baseline pada *temporal test set*:
1. **Heuristic Baseline:** Prediksi = penjualan album terakhir artis tersebut (atau median kategori untuk artis debut).
2. **Linear Baseline:** `Ridge` Regression pada `log1p(y)`.

Jika model kompleks tidak memberikan peningkatan berarti dibanding baseline sederhana, sistem harus memilih model yang lebih sederhana dan lebih mudah dijelaskan (*Occam's Razor*).

---

## 3. Analisis Error & Segmentasi (`RECOMMENDED`)

Sebelum model disetujui untuk *serving*, evaluasi wajib melaporkan performa terpecah per segmen guna mendeteksi bias:
- **Berdasarkan Segmen Volume Penjualan:** `< 10rb`, `10rb–100rb`, `100rb–500rb`, `> 500rb` kopi.
- **Berdasarkan Status Artis:** Artis *Debut* vs Artis *Comeback* (memiliki riwayat album sebelumnya).
- **Berdasarkan Tipe Rilis:** Full Album vs Mini Album vs Single Album.
- **Berdasarkan Waktu:** Stabilitas error dari kuartal ke kuartal pada *test set*.

---

## 4. Kriteria Kelayakan Model (*Promotion Gate*) (`RECOMMENDED`)

Sebuah `model_version` hanya dapat dipromosikan ke status `active` di produksi jika memenuhi syarat berikut:
1. **Bebas Data Leakage:** Lolos pemeriksaan *feature cutoff* ($t \le T_0$).
2. **Mengalahkan Baseline:** Memiliki RMSLE dan MdAPE lebih baik daripada *Heuristic Baseline* dan *Linear Baseline* pada *temporal test set*.
3. **Reproducible:** Metadata dataset hash, versi library, dan skor evaluasi lengkap tersimpan di `metadata.json` dan `model_versions`.
4. **Interval Ketidakpastian Terkalibrasi:** Menyediakan statistik error empiris (misal *residual quantiles* p10/p90 atau MdAPE per segmen) untuk ditampilkan bersama prediksi.

---

## 5. Penolakan Klaim Prematur & Status Audit Data (`CONFIRMED`)

Sesuai prinsip penelitian proyek ini, **tidak ada target akurasi arbitrer (misal "harus R² > 0.90") yang ditetapkan sebelum EDA**. Berdasarkan hasil audit kelayakan data, baik target 7 hari maupun 30 hari saat ini berstatus **`NO-GO`** hingga tersedia dataset *ground truth* yang terverifikasi secara hukum dan metodologis (tidak mencampur Hanteo vs Circle dan tidak menyamakan penjualan bulan kalender dengan penjualan 30 hari pertama).

---

## 6. Implementasi Evaluasi Stage 3 & Hasil

**Hasil evaluasi 7 hari: tidak ada. Hasil evaluasi 30 hari: tidak ada.** Tidak ada dataset berlisensi, sehingga tidak ada angka MAE/RMSE/R² yang dapat dilaporkan. Angka dari fixture sintetis di `ml/tests/` hanya memverifikasi mekanika kode dan **bukan hasil penelitian**.

Kerangka yang sudah diimplementasikan (`kpop_ml.evaluation`, `kpop_ml.experiment`):
- **Metrik** per horizon pada validasi & test: MAE, RMSE, R² (skala asli), RMSLE, R² (skala log), MAPE, MdAPE (MAPE/MdAPE mengabaikan target 0); prediksi negatif di-*clip* ke 0.
- **Segmentasi** (§3): volume `<10k / 10k–100k / 100k–500k / >500k`, debut vs comeback, tipe album, kuartal.
- **Promotion gate** (§4), dicatat di `metadata.json`:
  - `beats_heuristic_baseline` / `beats_linear_baseline` = RMSLE **dan** MdAPE test lebih baik (bila model terpilih adalah Ridge, perbandingan linear tercatat `null`).
  - `feature_cutoff_enforced` (dijamin oleh konstruksi fitur + test).
  - `residual_quantiles_validation` (p10/p50/p90 residual log) sebagai dasar interval ketidakpastian.
  - `eligible_for_phase4_review` — **hanya** kelayakan untuk ditinjau di Stage 4, bukan status siap produksi. Semua artefak berlabel `RESEARCH_ONLY`.

---

## 7. Penegakan di Stage 4 (Desember 2026)

- **Hasil evaluasi yang tersedia: tidak ada.** Tidak ada model 7d maupun 30d yang dievaluasi pada data nyata; aplikasi tidak menampilkan metrik apa pun selain yang tercatat di `metadata.json` artefak yang dimuat.
- Loader (`kpop_ml.inference.load_artifact`) **menolak** artefak dengan `eligible_for_phase4_review != true`, sehingga kriteria §4.2 ditegakkan otomatis. Kriteria §4.1 (`feature_cutoff_enforced`), §4.3 (versi library, hash artefak, versi skema fitur), dan §4.4 (residual quantile → rentang estimasi) juga diperiksa/dipakai saat *serving*.
- Persetujuan akhir tetap manusiawi: model hanya dilayani bila operator mengisi `ML_MODEL_<H>_PATH`. Lolos gate ≠ siap produksi; label `RESEARCH_ONLY` dipertahankan dan ditampilkan di UI.
- Informasi kualitas yang ditampilkan ke pengguna (`GET /api/v1/models/active`): metrik test model terpilih (MdAPE, RMSLE, MAE, jumlah album test), periode test, dataset & lisensi, dan rentang p10–p90 per prediksi.
- Pengujian jalur *serving* memakai artefak **sintetis** yang dibuat di dalam test (`ml/tests/test_inference.py`, `backend/tests/ml_fixtures.py`); gate artefak sintetis dipaksa `true` hanya di test agar jalur sukses bisa diuji. Angka dari artefak tersebut tidak pernah dilaporkan.
