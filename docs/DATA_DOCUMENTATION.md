# Data Documentation — K-pop Machine Learning

Dokumen ini merangkum hasil riset sumber data eksternal serta **hasil audit kelayakan dataset historis** (*Dataset Audit & Data Feasibility Phase*) untuk ketiga fitur MVP.

---

## 1. Prinsip Dasar Keandalan Data (`CONFIRMED`)

1. **Pemisahan Dimensi Metrik:** Penjualan album fisik, metrik streaming/popularitas audio, dan engagement video adalah entitas yang berbeda dan **tidak boleh disamakan**.
2. **Spotify Popularity Score ≠ Jumlah Stream:** Skor popularitas Spotify (0–100) adalah metrik algoritmik berbasis volume dan *recency*, bukan angka jumlah streaming aktual.
3. **YouTube Views ≠ Penjualan Album Fisik:** Jumlah tayangan video adalah metrik engagement video, bukan indikator langsung pembelian album fisik.
4. **Monthly Sales ≠ First-30-Day Sales:** Penjualan bulan kalender (tanggal 1 s.d. akhir bulan) tidak boleh disamakan dengan akumulasi 30 hari pertama sejak tanggal rilis ($T_0$ s.d. $T_0+30$).
5. **Kepatuhan Hukum & ToS:** Proyek ini **tidak melakukan scraping tanpa izin** dan tidak menggunakan dataset dengan lisensi tidak jelas untuk rilis open source.

---

## 2. Audit Sumber Data & Dataset Kandidat

### 2.1 Tabel Penilaian Kandidat Dataset Penjualan Album

Kriteria penilaian: (1) Legalitas & Lisensi, (2) Kredibilitas Sumber, (3) Kelengkapan Data, (4) Konsistensi Metodologi, (5) Cakupan Historis, (6) Kesesuaian Target 7 Hari, (7) Kesesuaian Target 30 Hari, (8) Keberlanjutan Jangka Panjang.

| Kandidat Sumber / Dataset | Pemilik & URL | Lisensi | Asal Data & Cakupan | Temuan Kualitas & Keterbatasan | Status Audit |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Kaggle: Kpop 4th gen Sales** | *daffa shiddiq* (`hakeem`) — `https://www.kaggle.com/datasets/hakeem/kpop-4th-gen-sales` | **Unknown** (tidak dicantumkan) | Tidak terdokumentasi jelas; 11 grup gen-4 (2017–2021), ~4.44 KB, 7 kolom (`Artist`, `title`, `date`, `country`, `sales`, `peak_chart`) | Sampel terlalu kecil, bias seleksi ekstrem (hanya 11 grup gen-4), mencampur wilayah (`KOR`/`JPN`), tidak memisahkan jendela 7d vs 30d, lisensi tidak aman untuk open source. | **`REJECTED`** |
| **Kaggle: KPop Online Merchandise Prices** | `ericwan` — `https://www.kaggle.com/datasets/ericwan/kpop-online-merchandise-prices` | **CC0: Public Domain** | Harga ritel merchandise/album dari toko resmi (JYP, SM, dll.) | Tidak berisi volume penjualan album fisik sama sekali (hanya harga produk). | **`REJECTED`** (untuk target penjualan) |
| **Studi Akademis XGBoost K-pop Sales (2025/2026)** | *Jurnal Riset Matematika* (artikel riset) | Artikel publik; dataset mentah **tidak dipublikasikan** | Penjualan historis agensi besar (HYBE, SM, JYP, YG) + YouTube/sosmed/Naver | Tidak ada repositori dataset terbuka yang dapat diunduh dan diverifikasi secara independen. | **`UNVERIFIED`** |
| **Figshare: `KPOP DATA.xlsx`** | DOI `10.6084/m9.figshare.12093648` | Terbuka (Figshare) | Data survei perilaku konsumen/fandom media sosial | Merupakan data survei kuesioner, bukan data historis penjualan album fisik. | **`REJECTED`** |
| **GitHub: `EX3exp/Kpop-lyric-datasets`** | `EX3exp` (GitHub) | Terbuka (cek repo) | >25.000 lagu & lirik dari chart bulanan Melon (2000–2023) | Berisi lirik dan metadata chart digital Melon, bukan penjualan album fisik. | **`REJECTED`** (untuk target penjualan fisik) |
| **GitHub: `charliezcr/Kpop-Data-Analysis` & `importdata/kpop-analysis`** | Komunitas GitHub | Bervariasi / Tidak terstandardisasi | Analisis bisnis agensi & data survei | Tidak menyediakan ground truth penjualan fisik 7-hari / 30-hari terverifikasi beserta lisensi redistribusi jelas. | **`UNVERIFIED`** |
| **Wikipedia: List of best-selling albums in South Korea** | Wikimedia / Kontributor (`en.wikipedia.org`) | **CC BY-SA 4.0** | Agregasi kumulatif dari Circle/Gaon & MIAK | Hanya mencakup album terlaris sepanjang masa (*survivorship bias* berat), tidak memiliki data 7 hari atau 30 hari pascarilis, dan tidak mencakup artis kecil/menengah. | **`REJECTED`** (untuk ML target; hanya referensi kumulatif) |
| **Circle Chart (Official Web)** | KMCA — `https://circlechart.kr` | Hak cipta KMCA; dilarang scraping massal | *Wholesale shipments* (B2B) mingguan, bulanan, tahunan | Kredibilitas tertinggi untuk B2B shipments, namun **tidak ada public API**. Bulanan memakai bulan kalender (bukan 30 hari sejak rilis). | **`PARTIALLY VERIFIED`** (Terbatas akses manual/B2B) |
| **Hanteo Chart (Official Web)** | Hanteo Global — `https://www.hanteochart.com` | Hak cipta Hanteo Global; dilarang scraping | *Retail sales* (B2C) real-time/harian/mingguan (*First-Week / Chodong*) | Kredibilitas tertinggi untuk penjualan 7 hari (*Chodong*), namun **tidak ada public API** dan dilarang scraping. | **`PARTIALLY VERIFIED`** (Terbatas akses manual/B2B) |
| **Situs Arsip Fan (Soridata, Korean Sales, Kpopping)** | Pengelola independen | Hak cipta situs masing-masing; tidak berlisensi open data | Agregasi sekunder dari Circle/Hanteo | Tidak memiliki lisensi redistribusi untuk proyek open source; dilarang melakukan scraping otomatis tanpa izin. | **`REJECTED`** (untuk ingestion otomatis/open source) |

---

## 3. Audit Kelayakan Target Machine Learning

### 3.1 Target 7 Hari (*First-Week Physical Album Sales*)
- **Definisi Domain:** Dalam industri K-pop, jendela 7 hari pertama pascarilis ($T_0$ s.d. $T_0+6$) sesuai dengan metrik **Hanteo First-Week Sales (*Chodong*)**.
- **Hasil Audit Data:**
  - Secara konseptual, definisi pengukuran 7 hari sangat konsisten di Hanteo Chart.
  - **Namun, saat ini TIDAK ADA dataset terbuka berlisensi jelas** (di Kaggle, akademis, atau GitHub) yang menyediakan data historis *Chodong* dalam jumlah memadai (ratusan–ribuan album lintas agensi/generasi) beserta fitur pra-rilis ($t \le T_0$).
  - Data Hanteo hanya dapat diakses secara legal melalui kemitraan B2B atau pencatatan kurasi manual terbatas untuk keperluan riset non-komersial dengan atribusi.
- **Status Kelayakan Target 7 Hari:** **`NO-GO`** untuk langsung masuk ke tahap EDA/training saat ini (dapat ditinjau ulang menjadi `CONDITIONAL GO` hanya jika pemilik proyek menyetujui penyusunan dataset kurasi manual secara legal dan non-komersial).

### 3.2 Target 30 Hari (*First-30-Days Physical Album Sales*)
- **Hasil Audit Data:**
  - Selain ketiadaan dataset terbuka yang terverifikasi, ditemukan **masalah metodologis serius**:
    1. **Circle Chart Monthly** dan **Hanteo Monthly** melaporkan total penjualan per **bulan kalender** (tanggal 1 s.d. 28/30/31), **bukan** 30 hari pertama sejak tanggal perilisan ($T_0$). Album yang rilis tanggal 25 hanya tercatat 6–7 hari pada bulan tersebut.
    2. Menggabungkan dua bulan kalender menghasilkan jendela 31–61 hari, bukan 30 hari.
    3. Menggunakan data harian Hanteo untuk menjumlahkan tepat 30 hari pertama membutuhkan akses historis harian yang **tidak tersedia secara publik melalui API**.
- **Status Kelayakan Target 30 Hari:** **`NO-GO`** (belum ada sumber data legal yang menyediakan akumulasi tepat 30 hari pascarilis secara konsisten).

---

## 4. Audit Data Spotify, YouTube, dan MusicBrainz

### 4.1 Spotify Web API (`https://developer.spotify.com/documentation/web-api`)
- **Status Audit:** **`PARTIALLY VERIFIED`** (API resmi tersedia, namun metrik terbatas).
- **⚠️ Temuan Kritis (Desember 2026):** Spotify Web API Changelog Februari 2026 (`https://developer.spotify.com/documentation/web-api/references/changes/february-2026`) mencantumkan `popularity` (album) serta `followers` dan `popularity` (artist) sebagai **[REMOVED]**; per Desember 2026 belum ada *revert* untuk field tersebut (hanya `external_ids` yang di-*revert* pada Maret 2026). Akibatnya sinyal Spotify untuk ranking 50/50 dan metrik *Album Comparison* **berisiko tidak tersedia**. Implementasi menyimpan nilai tersebut sebagai `NULL` + `data_status = UNAVAILABLE` (tidak pernah `0`); keputusan produk pengganti masih **`PENDING`** pemilik proyek. Endpoint *batch* "Get Several Albums/Artists" juga dihapus; adapter hanya memakai `GET /albums/{id}` dan `GET /artists/{id}`.
- **Autentikasi & Rate Limit:** OAuth 2.0 *Client Credentials Flow* untuk katalog publik (`HTTP 429` jika melebihi batas laju).
- **Keterbatasan Development Mode:** Aplikasi baru dibatasi (maksimal 5 *allowlisted users* untuk alur user-auth), dan endpoint penting seperti **`audio-features`, `audio-analysis`, `recommendations`, serta `related-artists` mengembalikan `403 Forbidden`** tanpa persetujuan *Extended Quota*.
- **Metrik Tersedia vs Tidak Tersedia:**
  - *Tersedia (Proxy):* `album.popularity` (0–100, algoritmik dengan *lag* beberapa hari) dan `artist.followers.total`.
  - *Tidak Tersedia:* Jumlah stream aktual per lagu/album dan histori *time-series* masa lalu.
- **Penggunaan pada Engagement-Based Ranking (`PENDING` Detail Final):**
  - Sistem membangun histori *popularity* secara mandiri melalui *snapshot* harian.
  - **Peringatan Ketat:** Perubahan *popularity score* antar-snapshot **hanya mencerminkan perubahan skor indikator algoritmik**, **bukan** pertumbuhan jumlah streaming aktual.
  - *Rekomendasi (`RECOMMENDED`):* Gunakan `album.popularity` terbaru pada akhir periode (atau rata-rata *snapshot* valid dalam periode bulan tersebut) sebagai sinyal Spotify pada ranking 50/50. Metodologi final scoring Spotify masih berstatus `PENDING`.

### 4.2 YouTube Data API v3 (`https://developers.google.com/youtube/v3`)
- **Status Audit:** **`VERIFIED`** (dengan syarat kepatuhan *Developer Policies* ketat).
- **Autentikasi & Kuota:** API Key / OAuth 2.0; kuota default **10.000 unit/hari** (`videos.list` = 1 unit untuk max 50 video ID; `search.list` dibatasi ketat 100 panggilan/hari).
- **Strategi Pemetaan Album ke Video (`RECOMMENDED` / `PENDING` Aturan Final):**
  - Prioritaskan **Official Music Video (MV)** utama (`video_role = 'title_mv'`, `is_primary = TRUE`), dengan batas maksimal 1–2 video resmi terkurasi per album (misal `title_mv` + `performance`) di tabel `album_videos` untuk menghindari bias jumlah track dan beban kurasi.
  - Jika video dihapus atau di-*private* (`videos.list` tidak mengembalikan item), tandai status `UNAVAILABLE` dan kembalikan `null` pada API (jangan diisi `0`).
- **Cumulative Views vs Delta Views (`CONFIRMED`):**
  - `videos.list` hanya mengembalikan `viewCount`, `likeCount`, dan `commentCount` kumulatif. **Cumulative views dilarang disebut sebagai monthly views.**
  - Ranking bulanan wajib menghitung **perubahan views antar-snapshot ($\Delta$ views)** dalam periode berjalan. Jika *snapshot* gagal, gunakan *snapshot* terdekat dalam jendela toleransi atau tandai `STALE` bila melewati batas kesegaran.
- **Kebijakan Penyimpanan & Retensi Resmi (`CRITICAL` — `PENDING` Verifikasi Final):**
  - Berdasarkan *YouTube API Services Developer Policies* (`https://developers.google.com/youtube/terms/developer-policies`), statistik yang diambil sebagai **Non-Authorized Data** (via API Key publik tanpa OAuth pemilik channel) **tidak boleh disimpan lebih dari 30 hari kalender** tanpa di-*refresh* atau dihapus.
  - **Desain Retensi Terkendali:** Data mentah YouTube pada `external_platform_metrics` dikelola dengan status `VALID`, `STALE`, `EXPIRED` (`>= 30 hari`, wajib dihapus oleh job retensi), dan `UNAVAILABLE`. Hasil ranking bulanan (`monthly_rankings`) hanya menyimpan skor turunan (*percentile score* & peringkat), bukan statistik mentah YouTube jangka panjang. Kepatuhan final implementasi retensi masih berstatus `PENDING` verifikasi menyeluruh sebelum Stage 1 dimulai.

### 4.3 MusicBrainz API (`https://musicbrainz.org/doc/MusicBrainz_API`)
- **Status Audit:** **`VERIFIED`** (untuk metadata kanonis).
- **Lisensi:** Data inti berlisensi **CC0 1.0 Public Domain** (aman untuk *local caching* dan proyek open source).
- **Batasan:** Maksimal **1 request/detik per IP**, wajib menyertakan header `User-Agent` deskriptif.

---

## 5. Ringkasan Status Data & Keputusan Pending

| Item | Status | Keterangan |
| :--- | :--- | :--- |
| Physical Sales pada Stage 2 | `CONFIRMED` | **Tidak digunakan** dalam ranking Stage 2; tidak ada kewajiban kurasi manual pada Stage 2. Tetap dipertahankan sebagai potensi riset Stage 3 (`DEFERRED`). |
| Akuisisi Dataset Penjualan Fisik (7d & 30d) | **`NO-GO` / `PENDING` keputusan pemilik** | Diaudit ulang pada Stage 3 (§7): tidak ada dataset berlisensi; butuh lisensi kemitraan Hanteo/Circle. |
| Metodologi Final Spotify Scoring | `PENDING` | Menentukan apakah memakai *latest popularity* atau *period average popularity* pada ranking bulanan. |
| Aturan Final YouTube Video Mapping | `PENDING` | Menetapkan aturan resmi pemilihan video utama (`title_mv`) dan batas maksimal video per album. |
| Implementasi Final YouTube Retention | `PENDING` | Verifikasi akhir kepatuhan penyimpanan skor turunan & pembersihan *snapshot* 30 hari terhadap *YouTube API Services Developer Policies*. |
| Akses Extended Quota Spotify | `NOT APPLICABLE` (Stage 1–2) | `audio-features` tidak digunakan pada Stage 1–2. |

---

## 6. Status Implementasi Integrasi (Stage 1)

| Sumber | Status | Detail |
| :--- | :--- | :--- |
| MusicBrainz | **Selesai** (diuji dengan *mock*; live butuh `MUSICBRAINZ_USER_AGENT`) | `User-Agent` wajib & divalidasi; ≤ 1 req/detik (tidak bisa diturunkan); *retry/backoff* 503/429/5xx; paginasi *browse*. Album = *release group* (tipe default `album,ep`, tanpa *secondary type*); *release* representatif dipilih deterministik (tanggal paling awal → track terbanyak → MBID) dan bersifat *sticky*. Tanggal parsial (`YYYY`/`YYYY-MM`) disimpan `NULL`. `version_count`, `debut_date`, `is_title_track` tidak diisi karena tidak tersedia secara andal. Label grup disimpan sebagai relasi (saat ini/sebelumnya) di `artist_label_relations`, bukan sebagai "agensi" (lihat [METADATA.md](METADATA.md)). ID Spotify diambil dari *url-rels* MusicBrainz. |
| Spotify | **Selesai** (diuji dengan *mock*; live butuh kredensial) | *Client Credentials* + cache token (margin 60 detik), refresh otomatis saat 401, *retry* 429 dengan `Retry-After`. Snapshot harian *idempotent*; `popularity`/`followers` opsional (lihat temuan kritis §4.1). Pemetaan manual tersedia via `kpop link-spotify`. |
| YouTube | **`DISABLED / PENDING`** | Adapter `videos.list` (batch 50 ID) terisolasi dan hanya aktif dengan `YOUTUBE_COMPLIANCE_APPROVED=true`; **tidak ada** pipeline yang menyimpan statistik YouTube. Logika retensi (VALID→STALE ≥ 7 hari, hapus ≥ 30 hari) diuji, tetapi job-nya `BLOCKED`. Kepatuhan terhadap *Developer Policies* dan *Derived Metrics Policy* belum diverifikasi — penghapusan data mentah setelah 30 hari **tidak** otomatis mengizinkan penyimpanan skor turunan. |

Tidak ada dataset, katalog artis, atau data pihak ketiga yang disimpan di repositori.

---

## 7. Audit Ulang Dataset — Stage 3 *ML Research* (9 Desember 2026)

Semua kandidat di §2 dievaluasi ulang; tidak ada status yang dinaikkan tanpa bukti baru.

| Kandidat | Temuan baru (diverifikasi 9 Des 2026) | Lisensi / izin | 7d | 30d | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Circle Chart** (`https://circlechart.kr`, KMCA/KPIA) | Footer situs memuat larangan eksplisit: *"No unauthorized use for AI/ML training or text and data mining (TDM)."* Tersedia tautan "차트제휴신청" (permohonan kemitraan chart). Halaman API tidak resmi milik pihak ketiga (mis. *scraper* Apify) bukan izin dari KMCA. | Hak cipta; **TDM/ML dilarang tanpa izin** | Mingguan kalender, bukan sejak rilis | Bulanan kalender | **`REJECTED`** tanpa lisensi tertulis |
| **Hanteo Chart** (`https://www.hanteochart.com`) | Halaman chart mingguan publik (mis. `/en/charts/album/weekly/2025-W01`) hanya menampilkan peringkat top-20, judul, dan artis — **tanpa angka penjualan dan tanpa tanggal rilis**; periode = minggu kalender KST. Halaman *terms* (`/en/terms`, `/terms`) 404; satu-satunya jalur adalah formulir "Partnership". Laporan agregat (Hanteo News, mis. total H1 2026 = 49,53 juta kopi) hanya berisi angka terpilih, bukan dataset. | Hak cipta Hanteo Global; tidak ada lisensi data publik | Konsep *chodong* sesuai, data tidak tersedia | Tidak tersedia | **`PARTIALLY VERIFIED`** (hanya via kemitraan) |
| **Kaggle: Kpop 4th gen Sales** (`https://www.kaggle.com/datasets/daffashiddiq/kpop-4th-gen-sales`) | Halaman tidak dapat dibaca tanpa render/login; lisensi tetap tidak terverifikasi. Temuan §2 (11 grup, campuran wilayah, tanpa jendela 7d/30d) tetap berlaku. | Tidak diketahui | ✗ | ✗ | **`REJECTED`** |
| Wikipedia, situs arsip fan, Figshare, GitHub (§2) | Tidak ada perubahan yang mengatasi alasan penolakan. | — | — | — | Tetap seperti §2 |

**Dampak tambahan pada fitur pra-rilis:** `artist.followers`/`popularity` Spotify telah dihapus dari Web API (§4.1) dan YouTube masih `DISABLED`, sehingga **tidak ada sinyal pra-rilis eksternal** yang dapat dipakai saat ini; fitur hanya berasal dari metadata & riwayat penjualan pada dataset itu sendiri.

### 7.1 Kesimpulan Kelayakan Stage 3
- **Target 7 hari: `NO-GO`** · **Target 30 hari: `NO-GO`** — tidak ada dataset dengan lisensi jelas yang menyediakan target *release-aligned*. **Tidak ada EDA, training, maupun evaluasi pada data nyata** yang dilakukan.
- Data penjualan sintetis **tidak** digunakan sebagai pengganti. Fixture sintetis hanya ada di `ml/tests/` untuk menguji mekanika pipeline.

### 7.2 Alternatif yang Membutuhkan Keputusan Pemilik Proyek (`PENDING`)
1. **Lisensi kemitraan** dengan Hanteo Global (formulir *Partnership*) atau KMCA/Circle (*차트제휴신청*) yang secara tertulis mengizinkan riset/ML — satu-satunya jalur yang memenuhi target 7d (*chodong*) dan 30d tepat sejak rilis.
2. **Dataset kurasi manual** (`CONDITIONAL GO` di §3.1) — **hanya** jika pemilik sumber memberi izin; untuk Circle Chart hal ini dilarang tanpa izin (klausul TDM).
3. **Reformulasi target** (mis. memprediksi peringkat/eksistensi di chart, atau target bulan kalender) — mengubah definisi produk `CONFIRMED`, sehingga butuh keputusan eksplisit; tidak dilakukan.

Begitu dataset berlisensi tersedia, data dimasukkan melalui `ml/` dengan manifest lisensi (lihat [MODEL_TRAINING.md](MODEL_TRAINING.md) §6); tabel `sales_observations` (Stage 1) dapat diekspor lalu diubah menjadi target lewat `kpop-ml build-targets`.

## 8. Katalog Grup K-pop & Data Platform (14 Desember 2026)

### 8.1 Sumber & metode
| Data | Sumber | Metode | Catatan verifikasi |
| :--- | :--- | :--- | :--- |
| Grup (nama, alias, negara, tanggal/tahun debut, status bubar) | MusicBrainz (CC0, komunitas) | *Search* `type:group AND tag:"k-pop"` per tahun debut 2012–sekarang, lalu *lookup* per grup (`aliases+artist-rels+label-rels+url-rels`) | Data komunitas, bukan data resmi agensi. `source` + `catalog_synced_at` disimpan |
| Tipe grup (boy/girl/co-ed) | Teks *disambiguation* MusicBrainz | Hanya bila tertulis eksplisit | 350 dari 628 grup tidak menyebut tipe → `NULL` ("Tipe belum terverifikasi"), tidak ditebak |
| Agensi | Relasi label "recording contract" aktif paling awal | Proksi | Label rekaman ≠ selalu agensi manajemen |
| Member | Relasi "member of band" | Nama sesuai MusicBrainz (umumnya nama panggung), periode, atribut (`original`, dsb.) | **Nama asli & posisi tidak diambil** (tidak tersedia dari relasi ini) |
| Situs resmi / Spotify ID / channel YouTube | Relasi URL MusicBrainz (non-*ended*) | Hanya URL `/channel/UC…` (handle `@…` tidak di-*resolve*) | Channel = `MUSICBRAINZ_LINKED`, bukan verifikasi YouTube. Sebagian grup sub-unit berbagi channel (mis. channel agensi) |
| Generasi | Turunan `debut_year` | Gen 3 2012–2017, Gen 4 2018–2022, Gen 5 2023+ | Konvensi industri, bukan fakta absolut |

### 8.2 Cakupan aktual (impor 14 Desember 2026, `run_id 4de56d06…`, 628 diproses / 0 gagal)
| Metrik | Nilai |
| :--- | ---: |
| Grup | 628 (Gen 3: 192, Gen 4: 239, Gen 5: 197) |
| Tipe | girl 204, boy 73, co-ed 1, tidak diketahui 350 |
| Status | aktif 430, bubar 198 |
| Artis member (unik) | 1.594 (1.113 dengan keanggotaan aktif); 2.115 relasi keanggotaan |
| Grup dengan Spotify ID / channel YouTube / agensi / situs resmi | 554 / 356 / 197 / 201 |
| Grup dengan `country` ≠ KR atau kosong | 24 |

**Validasi cakupan:** jumlah hasil *search* (628) = jumlah yang diproses; tidak ada query yang terpotong batas 500. Cakupan **hanya** sebatas grup yang diberi tag `k-pop` di MusicBrainz — grup tanpa tag tersebut tidak masuk. Katalog **tidak** diklaim lengkap. Album hanya tersedia untuk grup yang sudah di-*ingest* (`kpop ingest musicbrainz --from-catalog`).

### 8.3 Spotify
- *Client Credentials Flow*, token di-*cache* & diperbarui sebelum kedaluwarsa; 401 → token diperbarui sekali; 429/5xx → retry dengan `Retry-After`.
- Pencocokan **hanya** via ID: Spotify artist ID dari MusicBrainz; album via `spotify_album_id` atau UPC persis (`external_ids.upc`, dipulihkan Maret 2026) = barcode MusicBrainz; track via posisi bila jumlah track sama. Album Spotify yang tidak cocok **tidak** dibuat (dihitung `unmatched`).
- `popularity` adalah indikator algoritmik 0–100, **bukan** jumlah stream; saat ini dihapus dari respons Web API (Feb 2026).
- **Status 14 Des 2026:** kredensial di `.env` ditolak Spotify (`400 invalid_client`). Sinkronisasi Spotify belum pernah berhasil; perlu kredensial baru dari Spotify Developer Dashboard.

### 8.4 YouTube Data API v3
- Tetap **`DISABLED / PENDING`** (`YOUTUBE_COMPLIANCE_APPROVED=false`). Bila disetujui: tampilan *live read-through* video terbaru channel tertaut, cache in-memory ≤ 24 jam, **tanpa** penyimpanan statistik di database, **tanpa** skor *engagement*/popularitas/ranking turunan, atribusi "Data from YouTube Data API v3".
- Hanya video yang `snippet.channelId`-nya sama dengan channel tertaut yang ditampilkan; tidak semua unggahan adalah MV resmi.
- Kuota: anggaran lokal `YOUTUBE_DAILY_QUOTA_UNITS` (default 2.000), 3 unit/grup tanpa cache, berhenti setelah `quotaExceeded` sampai reset (tengah malam waktu Pasifik).
- Verifikasi API nyata 14 Des 2026: `channels.list` + `playlistItems.list` berhasil (2 unit) melalui `tests/live`.
- **PENDING (keputusan pemilik proyek):** persetujuan penggunaan sesuai *YouTube API Services Terms & Developer Policies* (termasuk kebijakan privasi klien API & audit kepatuhan), penyimpanan statistik, dan metrik turunan.

## 9. Katalog Album (14 Desember 2026)

### 9.1 Akar masalah temuan uji manual ("fitur lain hanya menampilkan IVE")
Tidak ada ID atau filter yang di-*hardcode*: seluruh fitur membaca tabel `albums` yang sama. Penyebabnya ada di data:
1. Album hanya pernah di-*ingest* untuk IVE (11) dan NewJeans (2) saat simulasi. Impor katalog grup tidak mengambil album.
2. Artwork hanya diisi oleh sinkronisasi Spotify, yang tidak pernah berhasil karena kredensial ditolak (`invalid_client`). Akibatnya 0/13 album memiliki cover.

### 9.2 Sumber & metode
| Data | Sumber | Catatan |
| :--- | :--- | :--- |
| Album/EP, tanggal rilis, tipe, jumlah track, track | MusicBrainz *release browse* per grup (`status=official`, tipe `album`/`ep`) | Satu album = satu *release group*; rilis representatif dipilih secara deterministik |
| Klasifikasi album grup vs solo | Kredit artis pertama *release group* | Hanya album dengan grup sebagai artis utama yang disimpan: 17 *release group* (grup hanya *featured*/kolaborasi) dilewati. Album solo member tidak diambil |
| Kompilasi/live/remix/soundtrack | Tipe sekunder MusicBrainz | Dilewati (152 *release group*) |
| Artwork | Cover Art Archive (proyek MusicBrainz + Internet Archive), flag `cover-art-archive.front` pada data rilis | URL `release/<id>/front-500`; bila rilis representatif tidak punya artwork tetapi edisi lain di *release group* yang sama punya, dipakai `release-group/<id>/front-500`. Tidak pernah memakai artwork album lain. Cover dari Spotify tidak ditimpa |
| Spotify album ID | Relasi URL MusicBrainz pada rilis | Tanpa memanggil Spotify API |

### 9.3 Cakupan aktual (run `b4c24084…`, 628 grup)
| Metrik | Sebelum | Sesudah |
| :--- | ---: | ---: |
| Album (EP 1.397, album 309) | 13 | 1.706 |
| Grup yang memiliki album | 2 | 361 |
| Album dengan artwork | 0 | 1.691 (99,1%) |
| Album dengan Spotify album ID | 2 | 741 |
| Duplikat *release group* | — | 0 |

- Sebaran tahun rilis: 2010–2014: 78, 2015–2019: 486, 2020–2024: 773, 2025+: 366, tanpa tanggal: 3.
- Album terbanyak: ATEEZ 27, MONSTA X 26, TWICE 25, GOT7 23, SF9 22, BTOB 22, Stray Kids 22.
- Sebaran per grup: 1–4 album: 236 grup, 5–9: 75, 10–19: 40, 20+: 10.

### 9.4 Keterbatasan
- 267 grup tidak memiliki album/EP resmi di MusicBrainz (banyak grup baru hanya merilis *single*, yang tidak termasuk `MUSICBRAINZ_RELEASE_TYPES=album,ep`). Kartu albumnya menampilkan "Belum ada album".
- 74 grup belum memiliki Spotify Artist ID (`GET /api/v1/groups?spotify_linked=false`). Sinkronisasi Spotify belum dapat dijalankan sampai kredensial valid tersedia.
- `release_date` hanya diisi bila MusicBrainz memiliki tanggal lengkap (3 album tanpa tanggal).
- Artwork Cover Art Archive dimuat langsung dari `coverartarchive.org` → `archive.org` (redirect). Bila layanan itu tidak tersedia, UI menampilkan placeholder "No cover".
- Ranking tetap `BLOCKED` dan memakai *Complete Data Default*: tanpa data YouTube, tidak ada album yang masuk ranking utama. Prediksi tetap `UNAVAILABLE` (tidak ada model yang disetujui). Katalog album tidak mengubah kedua keputusan itu.
