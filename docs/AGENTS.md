# AGENTS.md — Panduan Kerja Agen AI & Kontributor Teknis

Dokumen ini menetapkan aturan operasional dan standar kualitas bagi setiap agen AI maupun kontributor manusia di repositori **K-pop Machine Learning**.

---

## 1. Strategi & Ruang Lingkup (`CONFIRMED`)

- **Strategi:** **Staged Development** (Stage 1: Data Foundation → Stage 2: Core Application → Stage 3: ML Research → Stage 4: ML Integration).
- **Fokus:** Portfolio teknis, keandalan data, kepatuhan ToS platform, transparansi metodologi, dan kesiapan open source (~100 pengguna awal) di bawah **MIT License** (hanya untuk *source code*).
- **Fitur Aktif (Stage 2):**
  1. **Album Comparison** (`POST /api/v1/albums/compare`, 2–4 album).
  2. **Top Albums This Month** (**Digital Popularity / Engagement Ranking**: *Engagement-Based*, 50% Spotify / 50% YouTube, *Percentile Rank*, *Complete Data Default* + *Partial Ranking* berlabel `PARTIAL SCORE`).
- **Fitur Stage 4 (terintegrasi, `UNAVAILABLE` tanpa model yang disetujui):**
  3. **Album Sales Prediction — 7 Days**
  4. **Album Sales Prediction — 30 Days**

---

## 2. Aturan Keras (*Hard Rules*) untuk Agen & Pengembang

1. **Patuhi Status Fitur:** Jangan mengimplementasikan fitur `DEFERRED` maupun mengubah status fitur menjadi aktif tanpa persetujuan eksplisit pemilik proyek. Stage 4 (endpoint prediksi) disetujui Des 2026; **mengaktifkan** model (mengisi `ML_MODEL_*_PATH`) tetap keputusan pemilik proyek.
2. **Jangan Memperluas Ruang Lingkup:** Jangan menambahkan fitur di luar cakupan atau mewajibkan kurasi manual *physical sales* pada Stage 2.
3. **Jangan Mengarang Data atau API:**
   - Jangan membuat dataset sintetis/palsu dan menyajikannya sebagai data penjualan asli.
   - Jangan melakukan *web scraping* otomatis tanpa izin terhadap situs yang melarangnya dalam ToS.
   - Jangan memasukkan dataset pihak ketiga ke dalam repositori di bawah lisensi MIT.
4. **Kejujuran Metrik Eksternal:**
   - Jangan pernah menyebut *Top Albums This Month* Stage 2 sebagai *physical sales ranking*.
   - Jangan pernah menyebut `Spotify popularity score` sebagai *actual streams* atau perubahan skornya sebagai pertumbuhan streams.
   - Jangan pernah menyebut `YouTube cumulative views` sebagai *monthly views* (wajib gunakan $\Delta$ views antar-snapshot).
   - Jangan menyamakan penjualan bulan kalender dengan penjualan 30 hari pertama pascarilis.
5. **Kebijakan Missing Data:** Jangan pernah mengisi data hilang dengan `0`. *Main Ranking* hanya untuk data lengkap; *Partial Ranking* harus terpisah dengan label `PARTIAL SCORE`.
6. **Kepatuhan Retensi YouTube:** Data mentah YouTube API wajib dikelola dengan status (`VALID`/`STALE`/`EXPIRED`/`UNAVAILABLE`) dan dihapus/di-*refresh* sebelum melewati batas 30 hari kalender. Jangan mengklaim kepatuhan penuh sebelum verifikasi kebijakan final selesai.
7. **Pencegahan Data Leakage (Stage 3–4):** Model prediksi saat rilis ($T_0$) dilarang menggunakan fitur pascarilis ($t > T_0$), dan validasi wajib menggunakan *temporal split*.

---

## 3. Konvensi Status Dokumentasi

- `CONFIRMED`: Keputusan yang telah disetujui pemilik proyek.
- `RECOMMENDED`: Usulan teknis yang belum disetujui sebagai keputusan final.
- `PENDING`: Detail yang masih membutuhkan keputusan atau verifikasi.
- `DEFERRED`: Fitur/pekerjaan yang ditunda ke tahap berikutnya.
- `NOT APPLICABLE`: Tidak relevan untuk tahap saat ini.

---

## 4. Gerbang Sebelum Implementasi (`CONFIRMED`)

Penulisan *source code* aplikasi (`frontend/`, `backend/`), instalasi *dependencies*, maupun pembuatan database **tidak boleh dimulai** sebelum pemilik proyek memberikan persetujuan eksplisit untuk memulai Stage 1.

> **Status gerbang (Desember 2026):** Stage 1–2 disetujui dan di-commit (`stage-2-core-application`). Stage 3 (*ML Research*) dimulai di branch `stage-3-ml-research`: pipeline riset tersedia, training **`NO-GO`** karena dataset. Stage 4 (*ML Integration*) dimulai di branch `stage-4-ml-integration`: jalur serving selesai, fitur prediksi `UNAVAILABLE` karena tidak ada model.

---

## 5. Aturan Implementasi Aktual (Stage 1–2)

1. **YouTube tetap terkunci:** `YouTubeClient` menolak dibuat tanpa `YOUTUBE_COMPLIANCE_APPROVED=true`; job `youtube_snapshot` selalu `BLOCKED` (belum ada pipeline penyimpanan) dan `youtube_retention` `BLOCKED` sampai persetujuan compliance. Jangan mengaktifkan flag ini tanpa keputusan tertulis pemilik proyek.
2. **Ranking tidak boleh mengunci keputusan `PENDING`:** job `monthly_ranking` menolak berjalan sampai `RANKING_TIE_METHOD`, `RANKING_MIN_COHORT_SIZE`, dan `RANKING_SPOTIFY_SIGNAL` diisi oleh pemilik proyek. Jangan memberi nilai default di kode.
3. **Missing data = `NULL`:** CHECK constraint `ck_monthly_rankings_complete_data_policy` dan skema API memastikan data hilang tidak pernah menjadi `0`; jangan melonggarkannya.
4. **Tidak ada katalog bawaan:** repositori tidak membawa daftar artis/album. Watchlist operator (`config/watchlist.txt`) di-*gitignore*.
5. **Fixture test bersifat sintetis:** nama/ID di `backend/tests` dan `frontend/src/test` hanya untuk pengujian dan tidak boleh dipakai sebagai data produksi.

## 6. Aturan Stage 3 (ML Research)

1. **Gerbang lisensi wajib:** data penjualan hanya dibaca melalui `kpop_ml.dataset.load_dataset` dengan manifest yang disetujui pemilik proyek. Jangan menyetel `approved_for_research: true` atas inisiatif agen.
2. **Tanpa data karangan:** jangan membuat, menyalin dari sumber tak berlisensi, atau men-*scrape* data penjualan (Circle Chart melarang TDM/ML tanpa izin). Fixture sintetis hanya di `ml/tests/` dan wajib berlabel.
3. **Tanpa klaim prematur:** jangan melaporkan metrik dari fixture sintetis, dan jangan menyebut model "siap produksi". Artefak selalu `RESEARCH_ONLY`.
4. **Isolasi (diperbarui Stage 4):** backend hanya mengimpor `kpop_ml.inference` (beserta modul fitur/target yang dipakainya) secara *lazy*; frontend tidak mengimpor `ml/`. Tabel `model_versions`/`predictions` tidak dibuat.
5. Dataset (`ml/data/`) dan artefak (`ml/artifacts/`, `*.joblib`) tidak boleh di-commit.

## 7. Aturan Stage 4 (ML Integration)

1. **Tanpa model dummy:** jangan membuat, melatih, atau mengonfigurasi model dari data sintetis/karangan untuk "mengaktifkan" fitur. Artefak sintetis hanya boleh dibuat di dalam test (`ml/tests`, `backend/tests/ml_fixtures.py`).
2. **Satu implementasi fitur:** fitur inferensi wajib memakai `kpop_ml.features`/`kpop_ml.inference`; jangan menyalin logika fitur ke backend. Perubahan fitur wajib menaikkan `FEATURE_SCHEMA_VERSION`.
3. **Jangan melonggarkan loader:** pemeriksaan gate, checksum, versi scikit-learn, skema fitur, dan horizon di `load_artifact` tidak boleh dilewati.
4. **Data hilang tetap hilang:** input wajib yang tidak ada → `INSUFFICIENT_DATA`; jangan mengisi riwayat penjualan atau tanggal yang tidak diketahui.
5. **Kejujuran UI:** setiap angka prediksi wajib tampil bersama label estimasi, rentang, versi model, dan keterbatasan.
