# Product Requirements Document (PRD) — K-pop Machine Learning

## 1. Tujuan Dokumen
Dokumen ini merinci kebutuhan fungsional, non-fungsional, batasan produk, dan kriteria penerimaan untuk tiga fitur MVP platform **K-pop Machine Learning**.

---

## 2. Fitur 1: Album Sales Prediction (`CONFIRMED`)

### 2.1 Deskripsi
Sistem berbasis machine learning untuk memprediksi akumulasi penjualan album fisik K-pop pada dua horizon waktu setelah tanggal perilisan ($T_0$):
- **Horizon 7 Hari (`CONFIRMED`):** Akumulasi penjualan fisik 7 hari pertama pascarilis.
- **Horizon 30 Hari (`CONFIRMED`):** Akumulasi penjualan fisik 30 hari pertama pascarilis.

Kedua horizon **wajib diperlakukan sebagai target prediksi terpisah** (`CONFIRMED`) pada tahap awal karena dinamika pembelian awal (*fandom front-loading* / *Chodong*) berbeda dengan akumulasi 30 hari.

### 2.2 Kebutuhan Fungsional
- **FR-1.1:** Pengguna dapat memilih album (dari katalog atau input skenario fitur pra-rilis yang valid) untuk melihat prediksi penjualan 7 hari dan 30 hari.
- **FR-1.2:** Sistem menampilkan nilai prediksi terpisah untuk horizon 7 hari dan 30 hari beserta **indikator ketidakpastian / interval error historis** (misalnya MAE/MAPE model pada data uji).
- **FR-1.3:** Sistem menampilkan **versi model**, **tanggal evaluasi terakhir**, **sumber data acuan target** (misal Hanteo atau Circle — `PENDING` penetapan), serta **keterbatasan model** secara eksplisit di UI.
- **FR-1.4:** Sistem hanya menerima fitur yang tersedia pada atau sebelum tanggal rilis ($t \le T_0$) untuk mencegah *data leakage*.

### 2.3 Kriteria Penerimaan
- Prediksi 7 hari dan 30 hari dihasilkan oleh model/pipeline yang terdokumentasi dan terversi.
- Tidak ada klaim akurasi absolut; ketidakpastian prediksi selalu menyertai output.

---

## 3. Fitur 2: Album Comparison (`CONFIRMED`)

### 3.1 Deskripsi
Memungkinkan pengguna membandingkan **dua atau lebih album** (direkomendasikan 2 hingga 4 album per tampilan agar tetap terbaca — `RECOMMENDED`) secara berdampingan (*side-by-side*) menggunakan metrik yang adil dan dapat diverifikasi.

### 3.2 Dimensi Perbandingan
| Dimensi | Ketersediaan & Catatan | Status |
| :--- | :--- | :--- |
| Judul & Cover Album | Dari MusicBrainz / Spotify Web API | `CONFIRMED` |
| Nama Artis | Dari entitas `artists` terstandarisasi | `CONFIRMED` |
| Tanggal Perilisan | ISO-8601 (`YYYY-MM-DD`) | `CONFIRMED` |
| Penjualan Album Fisik (7d, 30d, Kumulatif) | Wajib mencantumkan sumber chart (Hanteo vs Circle) agar perbandingan adil | `CONFIRMED` |
| Riwayat Performa Penjualan | Time-series observasi penjualan jika tersedia untuk kedua album | `RECOMMENDED` |
| Metrik Spotify | `popularity` (0–100) & *artist followers*; **bukan** jumlah stream aktual | `CONFIRMED` |
| Metrik YouTube | `viewCount`, `likeCount`, `commentCount` dari official MV / audio | `CONFIRMED` |

### 3.3 Aturan Perbandingan Adil (*Fair Comparison Rules*)
- **FR-2.1:** Penjualan Hanteo (retail B2C) tidak boleh dibandingkan langsung dengan Circle Chart (wholesale B2B) tanpa label pembeda yang jelas.
- **FR-2.2:** Jika suatu metrik tidak tersedia untuk salah satu album, sistem wajib menampilkan status **"Data Tidak Tersedia"** (bukan angka `0`).
- **FR-2.3:** Setiap metrik eksternal wajib menampilkan *timestamp* pembaruan terakhir (`last_updated_at`).

---

## 4. Fitur 3: Top Albums This Month (`CONFIRMED`)

### 4.1 Deskripsi
Menampilkan daftar ranking album bulanan berdasarkan skor gabungan dari tiga dimensi (`CONFIRMED`):
1. Penjualan album fisik.
2. Metrik performa Spotify.
3. Performa dan engagement YouTube.

### 4.2 Metodologi & Transparansi
- **FR-3.1 Pemisahan Status Ranking (`CONFIRMED`):**
  - **Month-to-Date (MTD):** Ranking sementara untuk bulan berjalan, diperbarui secara berkala.
  - **Finalized:** Ranking bulanan yang sudah dikunci setelah bulan berakhir dan seluruh laporan periodik tersedia.
- **FR-3.2 Usulan Bobot (`RECOMMENDED` — BELUM FINAL):**
  - Penjualan fisik: `60%`
  - Spotify: `25%`
  - YouTube: `15%`
  - *Catatan:* Bobot ini **belum disetujui** untuk implementasi final dan harus dievaluasi ulang setelah kualitas serta kelengkapan data aktual terverifikasi.
- **FR-3.3 Kebijakan Normalisasi (`PENDING`):**
  - Karena skala penjualan fisik (ribuan–jutaan), Spotify popularity (0–100), dan YouTube views (ribuan–ratusan juta) sangat berbeda dan *right-skewed*, diperlukan metode normalisasi (direkomendasikan *log-transformed Min-Max* atau *percentile rank* dalam bulan yang sama — `RECOMMENDED`).
- **FR-3.4 Penanganan Data Tidak Tersedia (`PENDING`):**
  - Sistem **dilarang** otomatis mengisi data hilang dengan `0` atau mendistribusikan ulang bobot tanpa kebijakan yang disetujui secara eksplisit. Opsi kebijakan (misalnya: *exclude from composite ranking with flag*, atau *proportional weight redistribution dengan penandaan transparansi*) masih `PENDING`.
- **FR-3.5 Transparansi UI (`CONFIRMED`):**
  - Halaman ranking wajib menampilkan rumus/metodologi ringkas, bobot yang digunakan, sumber data per dimensi, dan waktu pembaruan terakhir.

---

## 5. Non-Functional Requirements (`RECOMMENDED`)

- **Kinerja:** Waktu respons API standar `< 500 ms` untuk endpoint query/ranking (dengan indexing PostgreSQL); inferensi ML `< 1000 ms` per permintaan.
- **Skalabilitas Awal:** Mendukung ~100 pengguna aktif dengan beban *read-heavy* (`CONFIRMED`).
- **Keterlacakan (*Traceability*):** Setiap prediksi dan skor ranking dapat ditelusuri kembali ke `model_version` dan `data_snapshot` yang menghasilkan angka tersebut.
- **Kepatuhan Lisensi & ToS:** Tidak ada penyimpanan melampaui batas ToS (terutama aturan caching 30 hari YouTube Data API) dan tidak ada scraping tanpa izin.
