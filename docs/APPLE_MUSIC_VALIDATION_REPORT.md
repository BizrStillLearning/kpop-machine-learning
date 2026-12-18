# Laporan Validasi Integrasi Apple Music

Tanggal: 18 Desember 2026. Kode yang diperiksa: branch `fix/apple-music-ingestion-integrity` pada commit `ab231d4`.

**Metode:** membaca kode, menjalankan automated test, menguji kasus tepi dengan HTTP tiruan, dan query read-only ke database lokal. Tidak ada panggilan ke Apple, dan tidak ada perubahan source code. Automated test hanya menulis ke `kpop_test`, database sekali pakai untuk test.

## 1. Kesimpulan Singkat

**Pembaruan 18 Desember 2026:** perbaikan P0 (`ab231d4`) sudah masuk `origin/main` lewat PR #9 (`6c9d4a9`). Isi `origin/main` identik dengan commit yang divalidasi laporan ini. Karena itu, sebutan "branch perbaikan" di bagian 3 sekarang juga berlaku untuk `main`.

**Integrasi tetap belum siap untuk ingestion data aktual.** Penyebab yang tersisa:

1. **Live validation BLOCKED.** Credential Apple belum ada, sehingga belum satu pun request dikirim ke Apple.
2. **Pemotongan chart tidak terdeteksi.** Chart yang terpotong tersimpan sebagai sukses tanpa peringatan (M2).

Perbaikan P0 menutup dua bug penyimpanan. Perbaikan itu tidak membuktikan bahwa integrasi berjalan dengan API Apple. Semua hasil test di bawah memakai respons tiruan.

## 2. Status Setiap Komponen

Tiga kolom status menjawab pertanyaan yang berbeda: apakah kodenya ada di `main`, apakah lulus automated test dengan respons tiruan, dan apakah terbukti dengan API Apple.

| Komponen | Implementasi di `main` | Automated test (mock) | Live API | Keterangan |
| :--- | :--- | :--- | :--- | :--- |
| Konfigurasi | Ada | Lulus | BLOCKED | Tiga variabel wajib belum ada di `.env` |
| Developer token | Ada | Lulus | BLOCKED | Belum pernah diterima server Apple |
| Pengambilan chart | Ada, dengan celah | Lulus | BLOCKED | Pemotongan chart tidak terdeteksi (M2) |
| Mapping ke katalog | Ada | Lulus | BLOCKED | Hanya lewat UPC. Tingkat kecocokan belum terukur |
| Penyimpanan snapshot | Ada, termasuk perbaikan P0 | Lulus | BLOCKED | M1 selesai |
| Penanganan error | Ada | Sebagian lulus, sisanya diuji dengan skrip sementara | BLOCKED | Detail error Apple tidak tersimpan (M7) |
| Idempotency | Ada | Lulus | BLOCKED | Penggantian per hari dan constraint unik. Dua run bersamaan belum diuji |
| Scheduler | Job ada, penjadwal tidak ada | Belum ada test permanen | Tidak berlaku | M3 |
| Observability | Sebagian | Sebagian | Tidak berlaku | M4, M6, M7 |

Data aktual pada saat validasi: 0 entri chart dan 0 run Apple Music.

## 3. Hasil Pemeriksaan Source Code

### 3.1 Konfigurasi dan autentikasi

- Token JWT ES256 berisi `kid`, `iss`, `iat`, dan `exp`. Masa berlakunya 12 jam, jauh di bawah batas Apple.
- Token disimpan di memori dan diperbarui 5 menit sebelum kedaluwarsa. Terbukti lewat uji tiruan.
- Konfigurasi kosong, file key hilang, atau key rusak menghasilkan `ConfigurationError` yang jelas.
- Private key hanya dibaca backend, tidak masuk log, dan `*.p8` diabaikan Git.
- Status `CONFIGURED` hanya berarti ketiga variabel terisi. File key tidak diperiksa.

### 3.2 Pengambilan chart

- Request: `GET /v1/catalog/{storefront}/charts` dengan `types=albums`, `chart=most-played`, dan `limit=200`.
- Halaman berikutnya diambil dari `next`. Tautan ke domain lain ditolak, sehingga token tidak terkirim ke luar Apple.
- Batasnya 5 halaman. Bila masih ada halaman berikutnya, sisanya dibuang tanpa peringatan (M2).
- Bila halaman kedua tidak memuat chart, halaman pertama tetap disimpan sebagai chart lengkap (M2).
- Satu album yang tidak sesuai skema menggagalkan seluruh chart storefront itu (M5).

### 3.3 Mapping dengan katalog MusicBrainz

- Album hanya ditautkan bila UPC sama persis dengan `albums.barcode`, dengan mengabaikan nol di depan.
- Bila ada lebih dari satu kandidat, album tidak ditautkan. Judul tidak pernah dipakai.
- Metadata MusicBrainz tidak diubah. Hanya `apple_music_album_id` yang diisi, dan hanya bila masih kosong.
- Tidak ada pemetaan artis. Nama artis disimpan sebagai teks.

| Kesiapan katalog | Jumlah |
| :--- | ---: |
| Total album | 1.706 |
| Punya barcode, sehingga bisa ditautkan | 1.241 (73%) |
| Barcode berawalan 88 | 827 |

Angka 73% adalah **batas atas, bukan perkiraan hasil**. Tiga faktor bisa menurunkannya:

- Katalog menyimpan satu barcode per album, padahal album K-pop sering punya banyak versi.
- Barcode bisa berasal dari rilisan fisik, sedangkan Apple memakai UPC digital.
- Single tidak masuk katalog, tetapi bisa muncul di chart.

### 3.4 Penyimpanan snapshot

- Setiap storefront disimpan dalam transaksi sendiri, lengkap dengan tanggal dan `ingestion_run_id`.
- Di branch perbaikan, chart kosong ditolak sebelum penghapusan. Error database membatalkan hanya storefront terkait.
- Tanggal snapshot memakai UTC. Run antara pukul 00.00 dan 08.59 waktu Korea tercatat sebagai hari sebelumnya.

### 3.5 Penanganan error

Hasil uji dengan HTTP tiruan. Konfigurasi test memakai 2 percobaan ulang, sedangkan default aplikasi 3.

| Kondisi | Perilaku |
| :--- | :--- |
| Timeout terus-menerus | Dicoba ulang dengan jeda 1 dan 2 detik, lalu storefront gagal |
| 429 tanpa `Retry-After` | Sama seperti timeout |
| 429 dengan `Retry-After: 600` | Jeda dibatasi 120 detik per percobaan, lalu gagal |
| 401 | Token dibuat ulang dan dicoba sekali lagi, lalu gagal |
| 403 dan 404 | Langsung gagal tanpa percobaan ulang |
| JSON tidak valid atau skema salah | Storefront gagal |
| Chart kosong | Storefront gagal, snapshot lama dipertahankan (branch perbaikan) |

Bila Apple meminta jeda lebih dari 120 detik, percobaan berikutnya terlalu cepat dan kemungkinan ditolak lagi. Storefront tetap dicatat gagal, jadi data tidak rusak.

### 3.6 Idempotency

- Run ulang pada hari yang sama mengganti chart hari itu. Hari lain tidak berubah.
- Constraint unik pada platform, storefront, chart, tanggal, dan posisi mencegah posisi ganda.
- Job terjadwal memakai advisory lock. Perintah CLI `kpop ingest apple-music-charts` tidak memakainya. Bila keduanya berjalan bersamaan, constraint unik tetap mencegah duplikasi, tetapi salah satu run bisa gagal. Kondisi ini belum diuji.
- Album yang sama bisa tersimpan di beberapa posisi bila halaman API tumpang tindih. Uji tiruan menghasilkan 3 baris untuk 1 album (M8).

### 3.7 Scheduler dan observability

- Job `apple_music_charts` terdaftar, tetapi `SCHEDULER_ENABLED_JOBS` kosong. Repository tidak memuat cron atau workflow.
- Job ini tidak bisa dipicu lewat HTTP.
- Run berstatus `partial` dilaporkan sebagai job `succeeded` dengan kode keluar 0. Kegagalan KR setiap hari tidak akan terlihat oleh cron (M4).
- `ingestion_runs` mencatat jumlah entri dan error. Jumlah album tertaut dan hasil per storefront hanya ada di output job (M6).
- Tidak ada alert bila snapshot berhenti masuk.
- Data chart belum dibaca oleh API atau halaman mana pun.

## 4. Hasil Automated Tests

| Pemeriksaan | Hasil |
| :--- | :--- |
| Test backend tanpa database | 92 lulus |
| Test backend dengan database, termasuk `test_schema.py` | 109 lulus |
| Di antaranya file test Apple Music | 16 lulus (7 unit, 9 integrasi) |
| Test live Apple Music (KR dan ID) | **Tidak dijalankan**: BLOCKED |

Hasil ini juga melengkapi `test_schema.py` (15 test) yang belum dijalankan dalam laporan perbaikan P0.

**Perilaku yang belum punya test permanen di repository:** timeout, 403, 404, pembaruan token mendekati kedaluwarsa, `next` ke domain lain, halaman kedua kosong, pemotongan di batas halaman, album tumpang tindih, dan job `apple_music_charts`. Sebagian besar sudah diuji dengan skrip sementara di luar repository untuk laporan ini.

## 5. Daftar Masalah dan Prioritas

| ID | Prioritas | Masalah | Bukti |
| :--- | :---: | :--- | :--- |
| M1 | P0, **selesai** | Perbaikan P0 belum digabungkan ke `main`. Sudah diperbaiki dan di-merge lewat PR #9 | `ab231d4` adalah bagian dari `origin/main` (`6c9d4a9`). Test ulang setelah merge: 9 test ingestion Apple Music dan 92 test tanpa database lulus |
| M2 | P1 | Chart terpotong disimpan sebagai lengkap, tanpa peringatan. Bisa mengganti snapshot yang lebih lengkap pada hari yang sama | Uji tiruan: berhenti di 5 halaman walaupun `next` masih ada, tanpa log. Halaman 2 tanpa chart: 1 entri, dianggap sukses |
| M3 | P1 | Tidak ada penjadwal, sehingga histori harian tidak akan terbentuk | `SCHEDULER_ENABLED_JOBS` kosong, tidak ada cron |
| M4 | P1 | Run `partial` terlihat sukses bagi penjadwal | Uji tiruan: status job `succeeded` |
| M5 | P2 | Satu album bermasalah menggagalkan seluruh chart storefront | Uji tiruan: 1 dari 2 album rusak, 0 tersimpan |
| M6 | P2 | Jumlah tertaut dan hasil per storefront tidak disimpan di database | Skema `ingestion_runs` |
| M7 | P2 | `error_summary` hanya memuat kode HTTP, tanpa kode error Apple. Penyebab 403 sulit dilacak | Pesan tersimpan: `apple_music: HTTP 403` |
| M8 | P2 | Album yang sama bisa tersimpan di beberapa posisi | Uji tiruan: 3 baris, 1 ID |
| M9 | P2 | Daftar storefront kosong (misalnya `,`) menghasilkan run `succeeded` dengan 0 entri | Uji tiruan |
| M10 | P2 | Jumlah entri ikut menghitung item tanpa atribut (B7 di laporan audit) | Laporan audit |
| M11 | P2 | `.env.example` lokal belum memuat variabel `APPLE_MUSIC_*` | Pencarian di file |

Tidak ada lagi masalah P0 yang terbuka. M2 sampai M11 masih terbuka. M2 bisa naik menjadi P0 bila uji live menunjukkan chart memang melebihi batas halaman.

## 6. Persyaratan Live Validation

### 6.1 Yang belum tersedia

| Kebutuhan | Status |
| :--- | :--- |
| Keanggotaan Apple Developer Program | Belum diketahui, perlu dipastikan pemilik proyek |
| `APPLE_MUSIC_TEAM_ID` | Belum ada |
| `APPLE_MUSIC_KEY_ID` (key dengan layanan MusicKit) | Belum ada |
| `APPLE_MUSIC_PRIVATE_KEY_PATH` (file `.p8` di luar repository) | Belum ada |

Variabel `APPLE_MUSIC_STOREFRONTS`, `APPLE_MUSIC_CHART_LIMIT`, dan `APPLE_MUSIC_MAX_PAGES` sudah punya default yang sesuai. Jangan mengirim isi key lewat chat atau menyimpannya di repository.

### 6.2 Urutan pengujian

1. Gabungkan perbaikan P0 ke `main`. **Selesai** (PR #9). Pastikan `main` lokal sudah diperbarui sebelum pengujian.
2. Jalankan test live tanpa penyimpanan, dari folder `backend`: `pytest tests/live -m live -k apple_music`.
3. Periksa respons asli untuk KR dan ID sesuai kriteria di bawah.
4. Jalankan ingestion pertama ke database non-production, lalu jalankan lagi pada hari yang sama untuk memastikan jumlah baris tidak bertambah.
5. Ukur jumlah album yang tertaut dan periksa sampelnya secara manual.

### 6.3 Kriteria lulus

| Pertanyaan | Kriteria |
| :--- | :--- |
| Apakah token diterima? | HTTP 200 untuk KR dan ID |
| Apakah chart `most-played` tersedia? | Ada album di kedua storefront |
| Apakah pagination lengkap? | `next` habis sebelum batas halaman, dan ukuran tiap halaman diketahui |
| Apakah ada album ganda antarhalaman? | Tidak ada ID berulang |
| Apakah `upc` tersedia? | Persentasenya dicatat |
| Berapa yang tertaut ke katalog? | Persentasenya dicatat, dan sampelnya benar |
| Apakah run ulang aman? | Jumlah baris tetap |

Test live yang ada hanya meminta 10 album dari satu halaman. Test itu membuktikan autentikasi dan bentuk respons dasar, **bukan** pagination, UPC, atau penyimpanan.

## 7. Rekomendasi Perbaikan

Butir 1 sudah selesai. Butir lainnya belum dikerjakan dan menunggu persetujuan.

1. **Selesai:** perbaikan P0 digabungkan ke `main` (M1).
2. **Sebelum ingestion pertama:** perlakukan `next` yang tersisa di batas halaman sebagai kegagalan atau peringatan (M2). Simpan kode error Apple agar uji live mudah dilacak (M7).
3. **Setelah uji live:** tentukan batas halaman dan penanganan halaman kosong berdasarkan respons asli. Putuskan M5 dan M8 dengan cara yang sama.
4. **Sebelum pengumpulan harian:** sediakan penjadwal (M3), buat run `partial` terlihat (M4), dan simpan hasil per storefront (M6).
5. **Tambahkan test permanen** untuk perilaku di bagian 4.

Peran Apple Music dalam ranking tetap PENDING. Bobot Spotify 50% / YouTube 50% dan metodologi tidak diubah.

## 8. Kesimpulan Kesiapan

| Tahap | Siap? | Syarat |
| :--- | :--- | :--- |
| Uji live tanpa penyimpanan | Belum | Credential |
| Ingestion pertama ke database non-production | Belum | Credential, uji live lulus, dan sebaiknya M2. Syarat M1 sudah terpenuhi |
| Ingestion harian | Belum | Uji live lulus, M2, M3, dan M4 |
| Dipakai di ranking atau tampilan | Belum | Data nyata dan keputusan pemilik proyek |

Kesiapan menurut jenis bukti:

- **Implementasi:** perbaikan P0 sudah ada di `main`. Celah P1 (M2, M3, M4) masih terbuka.
- **Automated test:** lulus dengan respons tiruan.
- **Live API:** BLOCKED. Kesesuaian dengan API Apple yang sebenarnya **belum terbukti**.

Selesainya P0 tidak mengubah kesimpulan: integrasi belum siap untuk ingestion live.
