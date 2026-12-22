# Rencana Implementasi Integrasi Apple Music

Tanggal: 18 Desember 2026. Acuan: `origin/main` pada `4a134f7` (PR #10 sudah digabungkan).

**Metode:** membaca source code, test, dan laporan sebelumnya, ditambah query read-only ke database lokal. Tidak ada kode, database, atau metodologi ranking yang diubah, dan tidak ada panggilan ke Apple.

| Status | Arti |
| :--- | :--- |
| CONFIRMED | Terbukti dari kode, test, atau data |
| PENDING | Menunggu keputusan pemilik proyek |
| BLOCKED | Tidak bisa dikerjakan sampai syaratnya tersedia |
| RECOMMENDATION | Usulan, belum disetujui |

Nomor M1–M11 merujuk ke [APPLE_MUSIC_VALIDATION_REPORT.md](APPLE_MUSIC_VALIDATION_REPORT.md). Gap baru dari audit ini bernomor G1–G4.

## 1. Ringkasan

**Apple Music belum dapat dipakai sebagai sumber data chart yang valid.** Alur dasarnya sudah lengkap di `main` dan lulus test dengan respons tiruan. Yang belum ada:

- jaminan bahwa chart yang tersimpan lengkap;
- bukti bahwa integrasi berjalan dengan API Apple;
- angka kecocokan chart dengan katalog;
- pengambilan data harian;
- pembaca data di API atau halaman aplikasi.

Pekerjaan T1, T2, dan T3 bisa dimulai sekarang tanpa credential.

## 2. Kondisi Implementasi Aktual

| Area | Kondisi | Status |
| :--- | :--- | :--- |
| Authentication dan token | Token ES256 dibuat di backend, berlaku 12 jam, dan diperbarui otomatis. Belum pernah diterima Apple | CONFIRMED di kode, live BLOCKED |
| API client | Retry untuk timeout, 429, dan 5xx. Token dibuat ulang sekali saat 401. `next` ke domain lain ditolak | CONFIRMED di kode, live BLOCKED |
| Chart ingestion | KR dan ID diproses terpisah. Chart terpotong tidak terdeteksi (M2) | CONFIRMED |
| Album matching | Hanya UPC yang sama persis, dan hanya pada saat ingestion (G1) | CONFIRMED |
| Snapshot persistence | Satu set per storefront per hari. Bug P0 sudah diperbaiki di `main` | CONFIRMED |
| Idempotency | Run ulang mengganti data hari yang sama. Constraint unik mencegah posisi ganda | CONFIRMED |
| Scheduler | Job ada, tetapi tidak diaktifkan dan tidak ada cron di repository | CONFIRMED |
| Logging | Awal dan akhir run tercatat. Run `partial` terlihat sukses (M4) | CONFIRMED |
| Automated tests | 201 test backend lulus pada `ab231d4`. Kode backend di `main` tidak berubah sejak itu | CONFIRMED |
| Live validation | Belum pernah dilakukan | BLOCKED |
| Data | 0 entri chart dan 0 run Apple Music | CONFIRMED |

**Kesiapan katalog untuk matching:**

| Album | Jumlah | Punya barcode |
| :--- | ---: | ---: |
| Seluruh katalog | 1.706 | 1.241 (73%) |
| Rilis 2026 | 185 | 141 (76%) |
| Rilis sejak Oktober 2026 | 35 | 24 (69%) |

Persentase ini batas atas. Tingkat kecocokan sebenarnya baru diketahui setelah T4.

## 3. Gap yang Ditemukan

### 3.1 Gap baru

| ID | Prioritas | Gap | Dampak |
| :--- | :---: | :--- | :--- |
| G1 | P1 | Entri chart hanya ditautkan saat ingestion. Tidak ada kode yang menautkannya lagi setelah katalog bertambah | Album baru yang masuk chart sebelum masuk katalog akan tetap tidak tertaut selamanya. Untuk chart, rilisan baru justru yang paling penting |
| G2 | P1 | Ketentuan Apple tentang penyimpanan histori, penampilan, artwork, dan atribusi belum pernah ditinjau dalam dokumentasi proyek | Data bisa telanjur dikumpulkan atau ditampilkan dengan cara yang tidak diizinkan |
| G3 | P2 | Katalog menyimpan satu barcode per album | Album dengan banyak versi atau dengan UPC digital berbeda bisa gagal tertaut |
| G4 | P2 | Private key hanya bisa dibaca dari file | Penyedia hosting yang dipilih harus mendukung secret berbentuk file |

G1 bisa diperbaiki tanpa mengambil ulang data, karena `chart_entries` sudah menyimpan UPC.

### 3.2 Gap dari laporan sebelumnya

| ID | Prioritas | Gap | Ditangani di |
| :--- | :---: | :--- | :--- |
| M1 | P0 | Perbaikan P0 belum di `main` | Selesai (PR #9) |
| M2 | P1 | Chart terpotong tersimpan sebagai lengkap | T1 |
| M3 | P1 | Tidak ada penjadwal | T6 |
| M4 | P1 | Run `partial` terlihat sukses bagi penjadwal | T2 |
| M5 | P2 | Satu album bermasalah menggagalkan seluruh storefront | Diputuskan setelah T4 |
| M6 | P2 | Hasil per storefront tidak disimpan | T2, lihat koreksi di bawah |
| M7 | P2 | Kode error Apple tidak tersimpan | T1 |
| M8 | P2 | Album yang sama bisa muncul di beberapa posisi | T3 untuk deteksi, diputuskan setelah T4 |
| M9 | P2 | Daftar storefront kosong menghasilkan run `succeeded` | T2 |
| M10 | P2 | Jumlah entri ikut menghitung item yang tidak disimpan | T2 |
| M11 | P2 | `.env.example` belum memuat `APPLE_MUSIC_*` | T2 |

**Koreksi untuk M6:** jumlah entri dan jumlah tertaut per storefront sudah bisa dihitung dari `chart_entries`, karena setiap baris memuat `ingestion_run_id`, `storefront`, dan `album_id`. Yang hilang hanya hasil run lama yang diganti pada hari yang sama. Karena itu, M6 cukup ditangani dengan log dan **tidak membutuhkan migration**.

## 4. Daftar Pekerjaan dan Acceptance Criteria

Semua pekerjaan berstatus RECOMMENDATION dan menunggu persetujuan.

### T1. Jaminan kelengkapan chart (M2, M7)

Dependency: tidak ada. Credential: tidak perlu.

Lingkup: `integrations/apple_music.py`, dan pesan error yang disimpan ingestion.

Acceptance criteria:
- Bila `next` masih ada saat batas halaman tercapai, storefront dicatat gagal dan snapshot lama dipertahankan. Pesannya menyebut `APPLE_MUSIC_MAX_PAGES`.
- Bila halaman lanjutan tidak memuat chart yang diminta, storefront dicatat gagal.
- `error_summary` memuat kode error Apple bila tersedia, tanpa token atau isi key.
- Chart yang selesai dalam batas halaman tetap tersimpan seperti sekarang.

Catatan: gagal secara jelas lebih aman daripada menyimpan chart terpotong. Bila uji live menunjukkan jumlah halaman lebih banyak, batasnya dinaikkan lewat konfigurasi.

### T2. Status dan log yang akurat (M4, M6, M9, M10, M11)

Dependency: tidak ada. Credential: tidak perlu.

Acceptance criteria:
- Job `apple_music_charts` memberi tanda kegagalan bila ada storefront yang gagal. Data storefront yang berhasil tetap tersimpan.
- Daftar storefront kosong menghasilkan error konfigurasi, bukan `succeeded`.
- Jumlah entri yang dilaporkan sama dengan jumlah baris yang tersimpan.
- Log akhir memuat jumlah entri dan jumlah tertaut per storefront.
- `.env.example` lokal memuat nama variabel tanpa nilai. File ini diabaikan Git, jadi perubahannya tidak ikut commit.

Perilaku job lain tidak berubah.

### T3. Perluasan test live (M8)

Dependency: T1. Credential: tidak perlu untuk menulis, perlu untuk menjalankan.

Acceptance criteria:
- Test live mengambil chart KR dan ID secara penuh, tanpa menyimpan ke database.
- Output melaporkan jumlah halaman, jumlah entri, jumlah ID ganda, dan persentase entri yang punya UPC.
- Output tidak memuat token, isi key, atau path key.
- Test di-skip bila credential belum ada.

### T4. Live validation

Dependency: T1, T2, T3, dan credential. Status: **BLOCKED**.

Acceptance criteria ada di bagian 8. Hasilnya dicatat di `APPLE_MUSIC_VALIDATION_REPORT.md`, termasuk keputusan untuk M5 dan M8.

### T5. Penautan ulang entri chart (G1)

Dependency: tidak ada secara teknis. Sebaiknya setelah T4, agar manfaatnya bisa diukur.

Acceptance criteria:
- Entri lama yang punya UPC dan belum tertaut akan ditautkan setelah albumnya masuk katalog.
- Aturannya sama dengan ingestion: UPC sama persis, kandidat tunggal, dan tidak pernah lewat judul.
- Posisi, tanggal, dan data chart lain tidak berubah.
- Menjalankannya dua kali memberi hasil yang sama.
- Metadata MusicBrainz tidak berubah.

Bila T4 menunjukkan kecocokan rendah karena perbedaan barcode (G3), buat pekerjaan terpisah untuk menyimpan beberapa barcode per album. Pekerjaan itu membutuhkan migration dan perubahan ingestion MusicBrainz, sehingga perlu persetujuan sendiri.

### T6. Pengambilan harian (M3, G4)

Dependency: T2, T4, peninjauan ketentuan (T8), dan pilihan penyedia penjadwal. Status: **PENDING**.

Acceptance criteria:
- Job berjalan sekali sehari dan tercantum di `SCHEDULER_ENABLED_JOBS`.
- Kegagalan satu storefront terlihat di penjadwal.
- Private key disediakan sebagai secret, bukan bagian dari image atau repository.
- Tujuh hari berturut-turut tercatat untuk KR dan ID. Hari yang gagal terlihat jelas.
- Zona waktu tanggal snapshot sudah diputuskan sebelum pengumpulan dimulai.

### T7. Pembaca data chart

Dependency: T4 dan T8. Sebaiknya setelah T5.

Acceptance criteria:
- Endpoint read-only mengembalikan chart per storefront dan tanggal, beserta waktu pengambilan.
- Album yang tidak tertaut tetap tampil dengan judul dan artis dari Apple, dan ditandai belum tertaut.
- Keterangan menyebut bahwa posisi chart bukan jumlah streaming.
- Tanggal tanpa snapshot ditampilkan sebagai tidak tersedia, bukan nol.
- Data tidak masuk ke ranking.

Tampilan di frontend dikerjakan setelah endpoint tersedia.

### T8. Peninjauan ketentuan Apple (G2)

Dependency: tidak ada. Pelaksana: pemilik proyek atau pihak legal. Status: **PENDING**.

Acceptance criteria: ada keputusan tertulis tentang penyimpanan histori chart, penampilan data, artwork, dan atribusi.

## 5. Urutan Pengerjaan

| Urutan | Pekerjaan | Bisa dimulai sekarang? | Syarat |
| :---: | :--- | :--- | :--- |
| 1 | T1 Kelengkapan chart | Ya | Persetujuan |
| 2 | T2 Status dan log | Ya | Persetujuan |
| 3 | T3 Perluasan test live | Setelah T1 | T1 |
| 4 | T4 Live validation | BLOCKED | T1–T3 dan credential |
| 5 | T5 Penautan ulang | Sebaiknya setelah T4 | Hasil T4 |
| 6 | T6 Pengambilan harian | PENDING | T2, T4, T8, dan penyedia penjadwal |
| 7 | T7 Endpoint dan tampilan | PENDING | T4, T8, dan sebaiknya T5 |

T8 dan penyiapan credential dikerjakan pemilik proyek secara paralel sejak awal. Keduanya menentukan kapan T4, T6, dan T7 bisa dimulai.

Histori chart harian hanya terbentuk sejak pengambilan dimulai. Endpoint yang dipakai mengembalikan chart saat ini, dan kode tidak punya cara mengambil tanggal yang sudah lewat. Penundaan T4 dan T6 berarti kehilangan histori.

## 6. Kebutuhan Credential dan Konfigurasi

| Variabel | Wajib | Kondisi |
| :--- | :---: | :--- |
| `APPLE_MUSIC_TEAM_ID` | Ya | Belum ada, BLOCKED |
| `APPLE_MUSIC_KEY_ID` | Ya | Belum ada, BLOCKED |
| `APPLE_MUSIC_PRIVATE_KEY_PATH` | Ya | Belum ada, BLOCKED |
| `APPLE_MUSIC_STOREFRONTS` | Tidak | Default `kr,id` |
| `APPLE_MUSIC_CHART_LIMIT` | Tidak | Default 200 |
| `APPLE_MUSIC_MAX_PAGES` | Tidak | Default 5, maksimal 50 |
| `SCHEDULER_ENABLED_JOBS` | Untuk T6 | Kosong |

Yang perlu disiapkan pemilik proyek:
1. Keanggotaan Apple Developer Program. Statusnya belum diketahui.
2. Key dengan layanan MusicKit. File `.p8` hanya bisa diunduh sekali.
3. File `.p8` disimpan di luar repository, lalu path-nya diisi di `.env`.

Isi key tidak boleh dikirim lewat chat, masuk Git, atau dipakai di frontend.

## 7. Automated Test Requirements

Semua test memakai respons tiruan dan key sintetis. Test yang lulus **tidak** membuktikan integrasi live.

| Pekerjaan | Test yang diperlukan |
| :--- | :--- |
| T1 | `next` tersisa di batas halaman. Halaman kedua tanpa chart. Snapshot lama tetap ada pada kedua kasus. Kode error Apple tercatat |
| T1 | Perilaku yang sudah ada tetapi belum punya test permanen: timeout, 403, 404, `next` ke domain lain, pembaruan token mendekati kedaluwarsa |
| T2 | Job dengan hasil `succeeded`, `partial`, dan `failed`. Daftar storefront kosong. Jumlah entri saat ada item tanpa atribut |
| T5 | Penautan setelah album ditambahkan. UPC dengan lebih dari satu kandidat. Judul sama tanpa UPC. Dijalankan dua kali |
| T7 | Respons dengan data, tanpa data, dan dengan album yang tidak tertaut |

Setiap perbaikan bug harus punya test yang gagal pada kode lama. Seluruh suite, ruff, dan mypy harus lulus sebelum merge.

Repository belum punya CI, jadi pemeriksaan ini masih dijalankan manual.

## 8. Live Validation Requirements

Status: **BLOCKED** sampai credential tersedia.

**Tahap A, tanpa penyimpanan:**

| Pemeriksaan | Kriteria |
| :--- | :--- |
| Autentikasi | HTTP 200 untuk KR dan ID |
| Ketersediaan chart | `most-played` berisi album di kedua storefront |
| Pagination | `next` habis sebelum batas halaman |
| Keunikan | Tidak ada ID album berulang. Bila ada, M8 harus diputuskan |
| UPC | Persentase entri yang punya UPC dicatat |

**Tahap B, dengan penyimpanan ke database non-production:**

| Pemeriksaan | Kriteria |
| :--- | :--- |
| Penyimpanan | Jumlah baris sama dengan jumlah entri yang diterima |
| Run ulang | Jumlah baris tidak bertambah pada hari yang sama |
| Kecocokan | Persentase tertaut dicatat per storefront |
| Ketepatan | Sampel album tertaut diperiksa manual, tanpa tautan yang salah |
| Album tidak tertaut | Sampelnya dikelompokkan: bukan K-pop, single, belum di katalog, atau barcode berbeda |

Perintah `kpop ingest apple-music-charts` menulis ke database di `DATABASE_URL`. Pastikan nilainya menunjuk database non-production sebelum Tahap B.

Tidak ada ambang minimum untuk persentase kecocokan. Angkanya dilaporkan ke pemilik proyek sebagai dasar keputusan berikutnya.

## 9. Keputusan yang Masih PENDING

| Keputusan | Dibutuhkan sebelum |
| :--- | :--- |
| Penyimpanan dan penampilan data menurut ketentuan Apple (T8) | T6 dan T7 |
| Penyedia penjadwal dan hosting | T6 |
| Zona waktu tanggal snapshot: UTC (sekarang) atau waktu Korea | T6 |
| Penanganan album bermasalah (M5) dan album ganda (M8) | Setelah T4 |
| Peran Apple Music dalam ranking | Di luar rencana ini |

Bobot Spotify 50% / YouTube 50% dan metodologi ranking tidak berubah.

## 10. Rekomendasi Task Pertama

**T1, jaminan kelengkapan chart.** Alasannya:

- Tidak membutuhkan credential, migration, atau keputusan produk.
- Mencegah data yang salah tersimpan sebagai data yang sah sejak snapshot pertama.
- Kode error Apple dibutuhkan untuk melacak masalah pada uji live.
- T3 dan T4 bergantung padanya.
