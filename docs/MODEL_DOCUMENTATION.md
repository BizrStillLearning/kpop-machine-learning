# Model Documentation — K-pop Machine Learning

> **Status Fitur (`CONFIRMED`):** **`DEFERRED` (Stage 3–4)**. Fitur *Album Sales Prediction* (7 hari & 30 hari) tetap menjadi tujuan penelitian, tetapi **tidak diimplementasikan** pada Stage 1–2 hingga tersedia dataset legal yang memenuhi syarat.

Dokumen ini mendefinisikan spesifikasi masalah machine learning, variabel target, desain fitur, strategi pencegahan *data leakage*, serta keterbatasan model untuk fitur **Album Sales Prediction**.

---

## 1. Definisi Masalah (*Problem Definition*)

- **Tipe Masalah:** *Supervised Tabular Regression*.
- **Tujuan:** Memprediksi akumulasi penjualan album fisik K-pop pada dua jendela waktu pascarilis ($T_0$):
  1. **Model Horizon 7 Hari (`CONFIRMED`):** Memprediksi total penjualan fisik hari ke-1 s.d. ke-7 setelah rilis ($Y_{7d}$).
  2. **Model Horizon 30 Hari (`CONFIRMED`):** Memprediksi total penjualan fisik hari ke-1 s.d. ke-30 setelah rilis ($Y_{30d}$).
- **Pemisahan Model (`CONFIRMED`):** Kedua horizon dilatih dan dievaluasi sebagai **dua target terpisah** pada tahap awal. Hal ini mencegah asumsi rasio tetap antara penjualan minggu pertama dan bulan pertama (misalnya album dengan *fansign* berulang memiliki ekor penjualan hari ke-8 s.d. ke-30 yang lebih panjang).

---

## 2. Evaluasi Kelayakan Machine Learning (*Feasibility Analysis*)

### Hasil Audit Data Terbaru (`NO-GO` Sementara untuk EDA/Training)
Berdasarkan hasil audit pada [DATA_DOCUMENTATION.md](DATA_DOCUMENTATION.md):
1. **Target 7 Hari (`NO-GO` saat ini):** Meskipun definisi *first-week sales* (*Chodong* Hanteo) jelas secara domain, **belum ada dataset terbuka berlisensi jelas** dengan jumlah sampel memadai dan fitur pra-rilis terverifikasi ($t \le T_0$).
2. **Target 30 Hari (`NO-GO` saat ini):** Selain ketiadaan dataset terbuka, sumber publik bulanan (Circle/Hanteo Monthly) mengukur **bulan kalender**, bukan **30 hari pertama pascarilis** ($T_0$ s.d. $T_0+30$). Menyamakan keduanya akan merusak validitas target.
3. **Ketersediaan Fitur Audio:** Endpoint `audio-features` Spotify tidak tersedia pada aplikasi *Development Mode* (`403 Forbidden`), sehingga tidak dapat diandalkan sebagai fitur wajib.

> **Kesimpulan:** Tahap EDA dan pelatihan model **tidak boleh dimulai** sebelum sumber ground truth penjualan fisik yang sah, konsisten, dan berlisensi jelas tersedia. Tidak ada klaim akurasi atau pemilihan algoritma final yang dilakukan pada tahap ini.

---

## 3. Variabel Target & Transformasi (`RECOMMENDED`)

- **Distribusi Target:** Penjualan album K-pop sangat **right-skewed** (rentang dari ratusan kopi untuk artis *niche/rookie* hingga jutaan kopi untuk grup papan atas).
- **Rekomendasi Transformasi:** Menerapkan transformasi `log1p(y)` saat training (dan mengembalikan ke skala asli dengan `expm1(y_hat)` saat evaluasi/inferensi) agar model tidak hanya terfokus pada *outlier* jutaan kopi. Keputusan final penggunaan transformasi log akan divalidasi saat EDA (`PENDING`).

---

## 4. Kandidat Fitur (*Feature Selection & Engineering*)

Seluruh fitur wajib mematuhi **Aturan Cutoff Waktu ($t \le T_0$)**.

| Kategori | Contoh Fitur Kandidat | Ketersediaan & Catatan |
| :--- | :--- | :--- |
| **Riwayat Artis** | Penjualan 7d/30d album sebelumnya (`prev_album_sales_7d`), rata-rata historis artis (`artist_rolling_mean_sales`), tren pertumbuhan (`sales_growth_ratio`) | Sangat krusial; nilai kosong untuk artis *debut* ditangani eksplisit (`is_debut = True`) |
| **Profil Artis** | Tipe artis (boy group, girl group, soloist), tahun debut / usia karier saat rilis, kategori agensi (Big 4 vs Mid-tier vs Indie — perlu definisi objektif) | Tersedia dari metadata terkurasi / MusicBrainz |
| **Karakteristik Album** | Jenis rilis (Full Album, Mini Album/EP, Single Album), jumlah track, jumlah versi fisik/edisi jika tersedia | Berpengaruh pada daya beli kolektor/fandom |
| **Kalender Rilis** | Bulan rilis, kuartal, hari dalam minggu, jarak hari sejak rilis sebelumnya (`days_since_last_release`) | Menangkap efek musiman & kelelahan daya beli fandom |
| **Sinyal Pra-Rilis (Jika Timestamp Terverifikasi)** | Spotify `artist_followers` dan `artist_popularity` *sebelum* $T_0$; jumlah views teaser MV *sebelum* $T_0$ | **Hanya boleh dipakai jika memiliki snapshot historis pra-rilis yang valid** |

### Fitur yang Dilarang untuk Prediksi Saat Rilis ($T_0$)
- Spotify `album_popularity` atau `track_popularity` yang diambil **setelah** rilis.
- YouTube `viewCount` / `likeCount` MV utama yang diambil **setelah** hari ke-1 s.d. ke-30.
- Peringkat chart mingguan/bulanan pada periode target.

---

## 5. Pencegahan *Data Leakage* (`CONFIRMED`)

1. **Temporal Cutoff Ketat:** Semua fitur agregat historis (rata-rata penjualan artis, rata-rata penjualan agensi) dihitung hanya menggunakan album yang rilis **strictly before** ($< T_0$) album yang sedang diprediksi.
2. **Preprocessing di Dalam Pipeline:** Imputasi missing values, scaling, dan target/ordinal encoding wajib dibungkus dalam `sklearn.pipeline.Pipeline` dan hanya di-`fit` pada data *training fold*.
3. **Entity Grouping:** Jika artis yang sama memiliki banyak album, evaluasi juga perlu memeriksa apakah model hanya menghafal identitas artis atau mampu menggeneralisasi ke periode waktu baru.

---

## 6. Keterbatasan Model & Ketidakpastian (`CONFIRMED`)

Model prediksi tidak dapat menangkap faktor eksternal mendadak yang tidak tercatat dalam data historis pra-rilis, antara lain:
- Kampanye *fansign* / *video call event* yang diumumkan mendadak setelah rilis.
- Fenomena viral tak terduga di media sosial (TikTok/Reels/Shorts).
- Kendala produksi atau distribusi fisik (*restock delay* dari pabrik).
- Kontroversi atau perubahan formasi anggota tepat menjelang/saat rilis.

Oleh karena itu, setiap prediksi di UI wajib disertai **estimasi ketidakpastian** (berbasis error historis pada *validation/test set*) dan penjelasan bahwa angka tersebut adalah estimasi statistik, bukan kepastian pasar.

---

> **Catatan Status Implementasi (Desember 2026):** Stage 1–2 telah diimplementasikan tanpa komponen ML apa pun — tidak ada training, artefak `.joblib`, tabel `model_versions`/`predictions`, maupun endpoint prediksi. Dokumen ini tidak berubah dan tetap `DEFERRED` (Stage 3–4).
