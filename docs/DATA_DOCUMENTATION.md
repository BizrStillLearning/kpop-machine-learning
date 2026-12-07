# Data Documentation — K-pop Machine Learning

Dokumen ini merangkum hasil riset sumber data eksternal, metode akses resmi, lisensi, batasan teknis, serta aturan integritas data yang berlaku pada proyek ini.

---

## 1. Prinsip Dasar Keandalan Data (`CONFIRMED`)

1. **Pemisahan Dimensi Metrik:** Penjualan album fisik, metrik streaming/popularitas audio, dan engagement video adalah entitas yang berbeda dan **tidak boleh disamakan**.
2. **Spotify Popularity Score ≠ Jumlah Stream:** Skor popularitas Spotify (0–100) adalah metrik algoritmik berbasis volume dan *recency*, bukan angka jumlah streaming aktual.
3. **YouTube Views ≠ Penjualan Album Fisik:** Jumlah tayangan video adalah metrik engagement video, bukan indikator langsung pembelian album fisik.
4. **Kepatuhan Hukum & ToS:** Proyek ini **tidak melakukan scraping tanpa izin** terhadap platform yang melarang akses otomatis dalam *Terms of Service*-nya.
5. **Status Verifikasi:** Sumber atau dataset yang belum diaudit kelengkapan dan lisensinya ditandai sebagai `PENDING` atau `UNVERIFIED`.

---

## 2. Ringkasan Riset Sumber Data

| Sumber | Kategori | API Publik | Autentikasi | Lisensi / ToS Utama | Status Kelayakan |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Circle Chart** | Penjualan Fisik (B2B Shipments) | Tidak Ada | N/A (B2B Partnership) | Hak cipta KMCA; dilarang scraping/redistribusi massal komersial | `PENDING` (Akses legal terbatas) |
| **Hanteo Chart** | Penjualan Fisik (B2C Retail) | Tidak Ada | N/A (B2B Partnership) | Hak cipta Hanteo Global; dilarang scraping otomatis | `PENDING` (Akses legal terbatas) |
| **Spotify Web API** | Streaming / Katalog Audio | Ada (REST v1) | OAuth 2.0 (Client Credentials) | Spotify Developer Terms; pembatasan *Development Mode* | `CONFIRMED` (Dengan batasan) |
| **YouTube Data API v3** | Engagement Video | Ada (REST v3) | API Key / OAuth 2.0 | Google/YouTube API ToS; aturan caching max 30 hari | `CONFIRMED` (Dengan batasan) |
| **MusicBrainz API** | Metadata Artis/Album/Lagu | Ada (WS v2) | Tidak perlu key (wajib `User-Agent`) | Core Data: **CC0 1.0 Public Domain** | `CONFIRMED` |
| **Dataset Kaggle** | Dataset Historis | Unduh File / Kaggle API | Akun / Token Kaggle | Bervariasi per dataset (CC0, CC BY, atau Unknown) | `PENDING` (Perlu audit per dataset) |

---

## 3. Analisis Detail Setiap Sumber Data

### 3.1 Circle Chart (sebelumnya Gaon Chart)
- **Website Resmi:** `https://circlechart.kr` (dioperasikan oleh Korea Music Content Association / KMCA).
- **Metodologi Data:** Mengukur **pengiriman grosir (*wholesale shipments* / B2B)** dari distributor/agensi ke toko ritel domestik dan internasional, termasuk penyesuaian retur stok di akhir periode.
- **Ketersediaan API:** **Tidak ada public developer API**. Akses data resmi skala besar hanya melalui kemitraan B2B dengan KMCA.
- **Frekuensi Pembaruan:** Mingguan, bulanan, dan tahunan (tidak berfokus pada *real-time* harian).
- **Lisensi & Batasan:** Dilindungi hak cipta KMCA. Scraping otomatis massal dan redistribusi tanpa izin tertulis melanggar ketentuan penggunaan. Referensi manual non-komersial/penelitian wajib mencantumkan atribusi ke Circle Chart / KMCA.
- **Risiko:** Tidak adanya API resmi menjadi hambatan utama untuk pembaruan otomatis (*automated ingestion*).

### 3.2 Hanteo Chart
- **Website Resmi:** `https://www.hanteochart.com` (dioperasikan oleh Hanteo Global).
- **Metodologi Data:** Mengukur **penjualan ritel aktual ke konsumen (*B2C retail sales*)** secara *real-time* dari jaringan toko tersertifikasi (*Hanteo Family* seperti Ktown4u, Aladin, Yes24, dll.). Populer untuk metrik *First-Week Sales (Chodong)*.
- **Ketersediaan API:** **Tidak ada public developer API**. Akses resmi hanya melalui perjanjian lisensi B2B dengan Hanteo Global.
- **Frekuensi Pembaruan:** Real-time / harian, mingguan, dan bulanan.
- **Lisensi & Batasan:** Data eksklusif dan dilindungi ToS Hanteo Global. Penggunaan *unofficial wrapper/scraper* berisiko melanggar ToS dan sering rusak akibat perubahan frontend.
- **Perbedaan Krusial dengan Circle Chart:** Angka Hanteo dan Circle **tidak identik**. Circle sering lebih tinggi pada awal rilis karena menghitung stok yang dikirim ke toko (belum tentu terjual ke konsumen), sedangkan Hanteo hanya menghitung transaksi di toko tersertifikasi. **Keduanya tidak boleh dicampur tanpa pemisahan label sumber.**

### 3.3 Spotify Web API
- **Dokumentasi Resmi:** `https://developer.spotify.com/documentation/web-api`
- **Autentikasi:** OAuth 2.0 **Client Credentials Flow** (`POST https://accounts.spotify.com/api/token`) untuk akses server-to-server terhadap metadata katalog publik (artis, album, track). *Client Secret* wajib disimpan hanya di backend.
- **Rate Limits & Mode Akses:**
  - Mengembalikan `HTTP 429 Too Many Requests` jika melebihi batas laju.
  - Aplikasi baru berada di **Development Mode** (maksimal 5 *allowlisted users* untuk alur user-auth, serta pembatasan kuota).
  - **Pembatasan Endpoint Penting:** Berdasarkan perubahan kebijakan Spotify untuk aplikasi baru/Development Mode, endpoint seperti `audio-features`, `audio-analysis`, `recommendations`, dan `related-artists` mengembalikan `403 Forbidden` kecuali aplikasi memiliki persetujuan *Extended Quota*.
- **Metrik yang Tersedia & Keterbatasannya:**
  - `popularity` (0–100 pada objek track dan artist): Skor algoritmik berbasis total pemutaran dan *recency*, dengan *lag* beberapa hari. **Bukan jumlah stream absolut.**
  - `followers.total` pada objek artist.
  - **Tidak ada histori time-series resmi** dari API; proyek harus mengumpulkan *snapshot* harian secara mandiri sejak sistem berjalan.

### 3.4 YouTube Data API v3
- **Dokumentasi Resmi:** `https://developers.google.com/youtube/v3`
- **Quota Calculator:** `https://developers.google.com/youtube/v3/determine_quota_cost`
- **Autentikasi:** Google Cloud API Key (untuk data publik) atau OAuth 2.0.
- **Rate Limits & Kuota:**
  - Kuota default: **10.000 unit/hari** per proyek (reset tengah malam Pacific Time).
  - `search.list` dibatasi ketat (100 panggilan/hari atau biaya kuota tinggi), sedangkan `videos.list` (mengambil `statistics`: `viewCount`, `likeCount`, `commentCount`) hanya memakan **1 unit per panggilan** dan mendukung batch hingga 50 ID video per request.
  - *Strategi Efisien (`RECOMMENDED`):* Simpan ID video resmi secara terkurasi di database, lalu gunakan `videos.list` untuk pembaruan statistik berkala.
- **Lisensi & Aturan Penyimpanan (KRITIS):**
  - YouTube API Services ToS melarang penyimpanan/caching konten dan metadata API lebih dari **30 hari** tanpa penyegaran (*refresh*), kecuali memenuhi ketentuan audit kepatuhan tertentu untuk metrik publik agregat.
  - Wajib menampilkan atribusi YouTube dan tautan kebijakan privasi Google sesuai *branding guidelines*.

### 3.5 MusicBrainz API
- **Dokumentasi Resmi:** `https://musicbrainz.org/doc/MusicBrainz_API` (`https://musicbrainz.org/ws/2/`)
- **Autentikasi:** Tidak memerlukan API key, namun **wajib** menyertakan header `User-Agent` yang deskriptif (nama aplikasi, versi, dan kontak).
- **Rate Limits:** Maksimal rata-rata **1 request per detik** per alamat IP. Melebihi batas ini memicu `503 Service Unavailable`.
- **Lisensi:** Data inti (artis, rilis, track, label) berlisensi **CC0 1.0 Universal (Public Domain)** — sangat ideal untuk proyek open source dan *local caching*. Data pelengkap tertentu (anotasi, tag, rating) dan dokumentasi wiki berlisensi CC BY-NC-SA.
- **Kelengkapan K-pop:** Cukup baik untuk kanonikalisasi ID (`MBID`), namun kelengkapan detail edisi fisik K-pop (jumlah versi album, *photobook*, dll.) masih perlu divalidasi (`PENDING`).

### 3.6 Dataset Historis Kaggle
- **Status:** `PENDING` / `UNVERIFIED` (perlu pemilihan dan audit kandidat dataset spesifik).
- **Kriteria Audit Sebelum Digunakan:**
  1. Memverifikasi lisensi dataset di Kaggle (prioritaskan `CC0` atau `CC BY` dengan atribusi jelas; hindari dataset berlisensi `Unknown` untuk rilis open source).
  2. Memastikan asal angka penjualan (apakah Hanteo, Circle/Gaon, atau campuran).
  3. Memeriksa kelengkapan tanggal rilis, cakupan artis (boy group, girl group, soloist), dan konsistensi satuan.

---

## 4. Kesenjangan Data & Keputusan Terbuka (`PENDING`)

1. **Penentuan Sumber Ground Truth Penjualan Fisik:** Memutuskan apakah target 7-hari menggunakan Hanteo *First-Week Sales* dan 30-hari menggunakan Hanteo Monthly atau Circle Monthly (tanpa mencampur keduanya dalam satu target).
2. **Mekanisme Pembaruan Data Penjualan Fisik Berkelanjutan:** Karena tidak ada API publik Hanteo/Circle, tim perlu menyetujui alur *curated CSV import* / entri manual terverifikasi untuk fase MVP.
3. **Ketersediaan Audio Features:** Karena pembatasan Spotify API pada *Development Mode*, fitur audio (danceability, energy, tempo) tidak dapat diasumsikan tersedia (`PENDING`).
