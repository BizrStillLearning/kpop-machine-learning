# Project Overview — K-pop Machine Learning

## 1. Ringkasan Eksekutif

**K-pop Machine Learning** adalah proyek baru (*greenfield*) yang bertujuan membangun platform analitik dan machine learning untuk mengeksplorasi serta memprediksi performa album K-pop berdasarkan data historis yang dapat diverifikasi. Proyek ini dirancang dengan skala awal sekitar 100 pengguna dengan fokus utama pada **penelitian, keandalan data, kualitas rekayasa perangkat lunak, dan portfolio**.

---

## 2. Tujuan Proyek (`CONFIRMED`)

1. **Portfolio Teknis:** Menunjukkan kemampuan praktis end-to-end dalam Machine Learning Engineering, Data Engineering, Backend, dan Frontend development.
2. **Eksplorasi Ilmiah & Domain:** Menguji kelayakan pemodelan machine learning untuk memprediksi penjualan album fisik K-pop serta menyusun sistem ranking performa yang objektif.
3. **Keterverifikasian Data:** Hanya menggunakan sumber data yang jelas asal-usulnya, dapat diverifikasi, dan menghormati ketentuan penggunaan serta lisensi.
4. **Maintainability & Open Source Readiness:** Membangun arsitektur bersih, terdokumentasi dengan baik, dan siap dibuka sebagai proyek open source di masa depan.

---

## 3. Ruang Lingkup MVP (`CONFIRMED`)

MVP memiliki **tepat tiga fitur utama**:

1. **Album Sales Prediction**
   - Prediksi akumulasi penjualan album fisik **7 hari pertama** pascarilis.
   - Prediksi akumulasi penjualan album fisik **30 hari pertama** pascarilis.
   - Kedua horizon diperlakukan sebagai target prediksi terpisah pada tahap awal.
2. **Album Comparison**
   - Perbandingan dua atau lebih album menggunakan metrik yang benar-benar tersedia dan dapat dibandingkan secara adil (metadata, penjualan fisik, metrik Spotify, metrik YouTube).
3. **Top Albums This Month**
   - Ranking bulanan gabungan berdasarkan penjualan fisik, performa Spotify, dan performa YouTube.
   - Transparan dalam metodologi, normalisasi, penanganan data kosong, serta pemisahan status *month-to-date* dan *finalized*.

### Di Luar Ruang Lingkup MVP (`NOT APPLICABLE` untuk fase ini)
- Autentikasi pengguna kompleks, sistem pembayaran, atau langganan komersial.
- Prediksi real-time streaming detik-ke-detik atau *automated trading/betting analytics*.
- Rekomendasi lagu berbasis audio/user personalization.
- Scraping otomatis tanpa izin terhadap platform tertutup.

---

## 4. Target Pengguna & Skala (`CONFIRMED`)

- **Target Skala:** ~100 pengguna awal.
- **Profil Pengguna:**
  - *Recruiter / Reviewer Teknis:* Menilai kualitas arsitektur, dokumentasi, dan metodologi ML.
  - *Peneliti / Analis Musik K-pop:* Mengamati tren penjualan, membandingkan album, dan meninjau metodologi ranking.
  - *Penggemar K-pop:* Melihat perbandingan performa album dan ranking bulanan yang transparan.

---

## 5. Daftar Keputusan Terkonfirmasi vs Rekomendasi vs Pending

| Topik | Keputusan / Posisi | Status |
| :--- | :--- | :--- |
| Fitur MVP | Tepat 3 fitur: Album Sales Prediction, Album Comparison, Top Albums This Month | `CONFIRMED` |
| Horizon Prediksi | 7 hari dan 30 hari pascarilis sebagai target terpisah | `CONFIRMED` |
| Dimensi Ranking Bulanan | Gabungan Penjualan Fisik, Spotify, dan YouTube | `CONFIRMED` |
| Bobot Ranking (60/25/15) | Penjualan fisik 60%, Spotify 25%, YouTube 15% | `RECOMMENDED` |
| Kebijakan Missing Data Ranking | Penanganan jika salah satu platform tidak tersedia | `PENDING` |
| Sumber Utama Target Penjualan Fisik | Pemilihan antara Hanteo Chart vs Circle Chart sebagai ground truth 7-hari & 30-hari | `PENDING` |
| Technology Stack | Next.js + FastAPI + PostgreSQL + Scikit-learn + Joblib | `RECOMMENDED` |
| Lisensi Open Source | Pemilihan lisensi repositori (misal MIT atau Apache-2.0) | `PENDING` |

---

## 6. Risiko Utama & Strategi Mitigasi Awal

1. **Keterbatasan Akses Data Penjualan Fisik (Tinggi):**
   - *Temuan:* Circle Chart dan Hanteo Chart **tidak menyediakan public developer API**.
   - *Risiko:* Kesulitan memperoleh data historis dan pembaruan berkala secara legal dan terstruktur.
   - *Mitigasi:* Audit dataset historis terbuka (misalnya Kaggle dengan verifikasi lisensi) untuk baseline riset, serta merancang alur kurasi data terstruktur/CSV import dengan atribusi sumber yang jelas.
2. **Metodologi Chart Berbeda (Tinggi):**
   - *Temuan:* Hanteo mengukur *B2C retail sales* (toko tersertifikasi), sedangkan Circle Chart mengukur *B2B wholesale shipments*.
   - *Risiko:* Mencampur angka keduanya dalam satu target prediksi akan merusak validitas model.
   - *Mitigasi:* Memisahkan sumber data di level skema database dan mendefinisikan sumber target secara eksplisit.
3. **Keterbatasan Metrik Spotify & Aturan Caching YouTube (Sedang):**
   - *Temuan:* Spotify Web API tidak menyediakan jumlah streaming aktual (hanya *popularity score* 0–100), dan YouTube API membatasi penyimpanan/caching data di atas 30 hari tanpa audit kepatuhan.
   - *Mitigasi:* Dokumentasi transparan bahwa Spotify popularity bukan jumlah stream, serta merancang kebijakan retensi dan refresh data YouTube sesuai ToS.
4. **Data Leakage pada Prediksi Time-Series (Tinggi):**
   - *Mitigasi:* Menerapkan *temporal validation split* dan melarang penggunaan fitur pascarilis untuk memprediksi penjualan pada saat rilis.
