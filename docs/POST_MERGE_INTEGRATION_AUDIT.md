# Audit Integrasi Pasca-Merge (PR #8)

Tanggal: 18 Desember 2026. Objek: `main` pada commit `736a585` (sama dengan `origin/main`).

**Metode:** membaca kode, query `SELECT` pada database lokal `kpop` dalam mode read-only, uji logika dengan stub di memori, serta test yang tidak menyentuh database. Tidak ada source code, migrasi, atau isi database yang diubah. Tidak ada panggilan ke API eksternal.

**Arti status:**

| Status | Arti |
| :--- | :--- |
| CONFIRMED | Terbukti dalam audit ini dari kode, data, atau uji stub. Hasil dari audit sebelumnya disebut tanggalnya |
| PENDING | Menunggu keputusan pemilik proyek |
| BLOCKED | Tidak bisa berjalan sampai penghambatnya diselesaikan |
| RECOMMENDATION | Usulan, belum disetujui |

## 1. Executive Summary

**Belum ada data Spotify, YouTube, atau Apple Music di aplikasi.** Satu-satunya sumber yang terbukti mengalir sampai ke database adalah MusicBrainz (beserta URL cover dari Cover Art Archive).

| Sumber | Data di database | Status |
| :--- | :--- | :--- |
| MusicBrainz | 628 grup, 1.594 anggota unik, 1.706 album, 11.951 lagu | CONFIRMED berjalan |
| Spotify | 0 metrik | BLOCKED: Client Secret di `.env` sama dengan Client ID |
| YouTube | 0 metrik, 0 pemetaan video | BLOCKED: compliance PENDING, pipeline belum dibuat |
| Apple Music | 0 entri chart | BLOCKED: credential belum ada |

Temuan terpenting:

1. Ingestion Apple Music punya dua bug yang perlu diperbaiki **sebelum** credential dipasang. Respons kosong menghapus snapshot hari itu dan tetap dicatat sukses (B1). Error database menghentikan semua storefront dan meninggalkan run berstatus `running` (B2).
2. Halaman detail grup menghitung anggota dua kali bila MusicBrainz mencatat beberapa peran. Contohnya BLACKPINK punya 7 baris keanggotaan aktif untuk 4 orang (B3).
3. `popularity` Spotify yang sudah dihapus **masih dipakai** di ranking, snapshot, API, dan tampilan (B4).
4. Tidak ada penjadwal. `SCHEDULER_ENABLED_JOBS` kosong dan tidak ada konfigurasi cron di repository.
5. Data chart Apple Music belum bisa dipakai aplikasi. Tidak ada endpoint atau halaman yang membaca `chart_entries`.

Bobot ranking Spotify 50% / YouTube 50% tidak diubah.

## 2. Kondisi Aktual Setiap Integrasi

### 2.1 Apple Music

| Aspek | Temuan | Status |
| :--- | :--- | :--- |
| Konfigurasi | `APPLE_MUSIC_TEAM_ID`, `APPLE_MUSIC_KEY_ID`, dan `APPLE_MUSIC_PRIVATE_KEY_PATH` tidak ada di `.env` | BLOCKED |
| Autentikasi | Token ES256 dibuat di backend dan hanya diuji dengan key sintetis. Belum pernah diterima server Apple | BLOCKED |
| Pengambilan chart | Kode ada untuk KR dan ID, termasuk pagination. Hanya diuji dengan respons tiruan | BLOCKED |
| Mapping album | Hanya lewat UPC yang sama persis, tidak pernah lewat judul | CONFIRMED (kode) |
| Mapping artis | **Tidak ada.** Nama artis disimpan sebagai teks, tanpa ID artis Apple dan tanpa relasi ke `artists` | CONFIRMED |
| Snapshot | Satu set per storefront per hari (UTC). Run ulang mengganti hari yang sama. Punya bug B1 | CONFIRMED |
| Kegagalan API | Error API di satu storefront tidak menghentikan yang lain. Error database tidak tertangani (B2) | CONFIRMED |
| Pemakaian data | Tidak ada endpoint API atau halaman frontend yang membaca `chart_entries` | CONFIRMED |

**Cakupan mapping:** 1.241 dari 1.706 album (73%) punya barcode. Angka itu batas atas, bukan perkiraan hasil. Dua faktor bisa menurunkannya:

- Barcode MusicBrainz dapat berasal dari rilisan fisik, sedangkan Apple memakai UPC rilisan digital. Keduanya bisa berbeda untuk album yang sama.
- Katalog hanya mengambil tipe `album` dan `ep`, sehingga single di chart tidak akan punya pasangan.

**Belum dapat diuji tanpa credential:** penerimaan token, ketersediaan chart `most-played` untuk KR dan ID, jumlah entri sebenarnya, perilaku `next`, kelengkapan field `upc`, dan tingkat kecocokan dengan katalog.

### 2.2 Spotify

| Aspek | Temuan | Status |
| :--- | :--- | :--- |
| Credential | `SPOTIFY_CLIENT_SECRET` masih sama dengan `SPOTIFY_CLIENT_ID` (dicek ulang tanpa menampilkan nilainya) | BLOCKED |
| Autentikasi | HTTP 400 `invalid_client` pada uji live 15 Desember. Sekarang kode menolak konfigurasi ini sebelum mengirim request | BLOCKED |
| `popularity`, `followers` | Dihapus dari Web API sejak Februari 2026, tetapi masih dipakai di kode (B4) | CONFIRMED |
| Sinkronisasi katalog | Belum pernah berhasil: tidak ada run Spotify di `ingestion_runs`, dan 628 dari 628 grup tidak punya gambar | CONFIRMED |

Endpoint yang dipakai kode dan masih tersedia menurut changelog Spotify yang diperiksa 15 Desember: `GET /albums/{id}`, `GET /albums/{id}/tracks`, `GET /artists/{id}`, dan `GET /artists/{id}/albums`. Belum satu pun berhasil dipanggil live.

Fitur yang masih valid setelah credential diperbaiki:

- gambar grup dan cover pengganti;
- penautan album lewat UPC: 538 album punya barcode dan artis ber-ID Spotify, tetapi belum tertaut;
- penautan ID lagu.

Fitur yang tidak valid lagi: snapshot popularity, jumlah followers, pengurutan berdasarkan popularity, dan sinyal Spotify untuk ranking.

### 2.3 YouTube

| Aspek | Temuan | Status |
| :--- | :--- | :--- |
| API key | Terisi. Live test terakhir yang lulus: 15 Desember (channel dan daftar upload) | CONFIRMED |
| Compliance | `YOUTUBE_COMPLIANCE_APPROVED` = false, sehingga integrasi nonaktif | PENDING |
| Tampilan live per grup | Kode ada, tidak menulis ke database, terkunci oleh compliance | BLOCKED |
| Pemetaan video ke album | Belum ada kode yang mengisi `album_videos` | BLOCKED |
| Job `youtube_snapshot` | Placeholder yang selalu BLOCKED | BLOCKED |
| Perhitungan ranking | Data YouTube tidak dibaca selama compliance belum disetujui | CONFIRMED |

Risiko kepatuhan yang perlu ditinjau pemilik proyek atau pihak legal:

- **Metrik turunan.** Delta views dan persentil adalah turunan dari data YouTube. Izinnya belum dipastikan.
- **Penyimpanan.** Desain membatasi data mentah 30 hari, tetapi penghapusannya bergantung pada job yang belum dijadwalkan.
- **Pencabutan izin.** Job `youtube_retention` ikut diblokir bila compliance dimatikan. Data yang telanjur tersimpan tidak akan terhapus (B8).

### 2.4 MusicBrainz

Berjalan dan terbukti menyimpan data. Run terakhir 15 Desember: 628 grup dan 1.706 album, berstatus `succeeded`. Tiga run sebelumnya gagal atau parsial (dua HTTP 400, satu HTTP 503). Grup yang terkena HTTP 503 sudah tersinkron ulang.

## 3. Hasil Audit Katalog

### 3.1 Kelengkapan

| Entitas | Field kosong | Jumlah | Persentase |
| :--- | :--- | ---: | ---: |
| Grup (628) | Gambar | 628 | 100% |
| | Agensi (`agency_name`) | 431 | 69% |
| | Situs resmi | 427 | 68% |
| | Channel YouTube | 272 | 43% |
| | Album di katalog | 267 | 43% |
| | Anggota | 218 | 35% |
| | Tanggal debut lengkap (tahun tersedia untuk semua) | 186 | 30% |
| | ID Spotify | 74 | 12% |
| | Kategori | 29 | 5% |
| | Negara | 6 | 1% |
| Album (1.706) | ID Apple Music | 1.706 | 100% |
| | ID Spotify | 965 | 57% |
| | Barcode | 465 | 27% |
| | Cover | 15 | 1% |
| | Tanggal rilis | 3 | <1% |

**Katalog tidak boleh disebut lengkap.** Cakupannya:

- hanya grup dengan tahun debut 2012–2026, sehingga generasi sebelumnya tidak ada;
- hanya artis bertipe grup, tanpa katalog album solois;
- hanya rilisan `album` (309) dan `ep` (1.397), tanpa single.

Grup tanpa album atau anggota bisa berarti datanya memang tidak ada di MusicBrainz. Audit ini tidak memverifikasinya satu per satu.

### 3.2 Konsistensi identifier dan relasi

| Pemeriksaan | Hasil |
| :--- | :--- |
| Grup tanpa ID MusicBrainz | 0 |
| Barcode dipakai lebih dari satu album | 0 |
| Album tanpa lagu | 0 |
| `track_count` berbeda dari jumlah lagu tersimpan | 0 |
| Album yang pemiliknya bukan grup | 0 |
| Channel YouTube dipakai dua grup | 6 channel |
| Pasangan grup dan anggota dengan lebih dari satu baris | 23 pasangan |

Channel yang dipakai bersama: BOTOPASS/CrazAngel, ChaDongHyeop/DRIPPIN, HI-L/New-L, ICHILLIN'/ICHILLIN' J, 1CHU/HEYGIRLS, dan LIMELIGHT/MADEIN. Bila YouTube diaktifkan, kedua grup akan menampilkan video yang sama.

### 3.3 Duplikasi

- **Nama grup sama (tanpa membedakan huruf besar/kecil):** 3 pasang, yaitu Scarlet, DayDream, dan Girls on Top. Keterangan pembedanya menunjukkan grup berbeda, bukan duplikat.
- **Judul sama pada artis yang sama:** 4 judul (3 TREASURE, 1 iKON) dengan penulisan identik. Semuanya edisi berbeda dan sudah punya keterangan pembeda. Ada 1 pasangan lagi yang hanya berbeda huruf besar/kecil: DKB "Rebel" (28 April 2022) dan "REBEL" (13 April 2023). Tanggalnya berbeda dan keduanya belum punya keterangan pembeda, jadi perlu ditinjau.
- **Nama orang sama:** 97 nama. Nama panggung memang sering sama, jadi ini belum tentu duplikat. Belum ditinjau.
- **Keanggotaan ganda:** 23 pasangan. Sebagian karena beberapa peran pada periode yang sama (BLACKPINK, QWER, ONEWE), sebagian karena keluar lalu kembali (B.A.P, NCT DREAM). Tampilannya salah, lihat B3.

### 3.4 Metadata yang belum terverifikasi

- Tidak ada data yang diverifikasi ke sumber resmi. Seluruhnya berstatus dilaporkan oleh MusicBrainz, disimpulkan, atau kosong.
- 321 dari 599 kategori grup berasal dari tag komunitas MusicBrainz. Sisanya (278) dari teks keterangan pembeda.
- 264 grup punya relasi label. Relasi itu tidak selalu berarti agensi saat ini.
- 22 baris artis non-grup belum berupa orang biasa: 16 bertipe `character` dan 6 tanpa tipe (나리, 베리, 보연, 서나, 소미, JAYN).

## 4. Hasil Audit Data Pipeline

| Tahap | Temuan | Status |
| :--- | :--- | :--- |
| Scheduler | Registry job ada, tetapi `SCHEDULER_ENABLED_JOBS` kosong dan repository tidak memuat workflow atau cron. Data hanya berubah bila perintah dijalankan manual | CONFIRMED |
| Pemicu lewat HTTP | Nonaktif karena `SYNC_API_TOKEN` kosong. Job `apple_music_charts` juga tidak ada di daftar yang boleh dipicu | CONFIRMED |
| Ingestion | MusicBrainz berjalan. Spotify dan Apple Music belum pernah menghasilkan run | CONFIRMED |
| Snapshot | 0 baris untuk semua platform | CONFIRMED |
| Retry | Timeout, 429, dan 5xx dicoba ulang dengan jeda bertahap. Token 401 diperbarui sekali | CONFIRMED (unit test) |
| Penguncian | Advisory lock mencegah job yang sama berjalan bersamaan | CONFIRMED (kode) |
| Logging | Log JSON atau teks, dan log URL `httpx` dibatasi agar API key tidak bocor. Tidak ada alert | CONFIRMED (kode) |
| Riwayat run | Kesalahan konfigurasi terjadi sebelum run dibuat, sehingga tidak tercatat di `ingestion_runs` | CONFIRMED (kode) |
| Ranking bulanan | Tiga keputusan metodologi belum diisi. 0 `ranking_runs` | BLOCKED |

**Apakah data sampai ke aplikasi?**

| Sumber | API eksternal | Database | API aplikasi | Frontend |
| :--- | :---: | :---: | :---: | :---: |
| MusicBrainz | Ya | Ya | Ya | Ya |
| Spotify | Tidak | Tidak | Field ada, nilainya kosong | Tampil kosong |
| YouTube | Ya (uji 15 Desember) | Tidak, disengaja | Terkunci | Terkunci |
| Apple Music | Belum diuji | Tidak | Hanya status konfigurasi | Tidak ada |

## 5. Daftar Mock dan Placeholder

Tidak ditemukan mock atau data palsu di kode aplikasi (`backend/app`, `frontend/src` di luar test, dan `ml/kpop_ml`).

| Lokasi | Jenis | Keterangan |
| :--- | :--- | :--- |
| `backend/app/jobs/runner.py`, job `youtube_snapshot` | Placeholder | Handler kosong, selalu BLOCKED |
| `album_videos` | Tabel tanpa penulis | Dibaca ranking, tetapi tidak ada kode yang mengisinya |
| `chart_entries` | Tabel tanpa pembaca | Ditulis ingestion, tidak dibaca aplikasi |
| `ML_MODEL_7D_PATH`, `ML_MODEL_30D_PATH` | Kosong | Tidak ada model aktif, jadi prediksi tidak tersedia |
| `integration_status.py`, konstanta `PENDING` | Teks statis | Daftar ditulis manual dan tidak mengikuti konfigurasi |
| `quota_budget` dan cache YouTube | Batasan sementara | Penghitung per proses, tidak dibagi antar-worker |
| Fixture test backend, frontend, dan ML | Mock (wajar) | Hanya dipakai test |

## 6. Daftar Bug dan Risiko

### 6.1 Bug

| ID | Prioritas | Temuan | Bukti |
| :--- | :---: | :--- | :--- |
| B1 | P0 | `store_chart()` menghapus snapshot hari itu sebelum menyimpan. Chart kosong menghapus data yang sudah ada, dan run tetap `succeeded` | Uji stub: hasil `(0, 0)` dengan perintah `DELETE` terkirim. Status dari `RunStats.final_status()` |
| B2 | P0 | `AppleMusicChartIngestion.run()` hanya menangkap `AppError`. Error database menghentikan storefront berikutnya, dan run tertinggal `running` | Uji stub: `DataError` lolos, `finish` tidak dipanggil, 1 dari 2 storefront dicoba |
| B3 | P1 | Detail grup menghitung dan menampilkan baris keanggotaan, bukan orang. Anggota dengan beberapa peran muncul berulang, dan React key-nya ganda. Daftar grup memakai hitungan unik, jadi kedua halaman bisa berbeda | `group-detail.tsx:111,172,189`, `groups.py:242`, 23 pasangan di database |
| B4 | P1 | `popularity` dan `followers` yang sudah dihapus masih dipakai: sinyal ranking, snapshot harian, `sort_by=spotify_popularity`, detail album, dan halaman Compare | `ranking.py:102`, `spotify_pipeline.py:109`, `albums.py:29`, `comparison-result.tsx` |
| B5 | P1 | Status Spotify dilaporkan `CONFIGURED` walaupun credential pasti ditolak | `spotify_configured` = true saat secret sama dengan ID |
| B6 | P1 | Job `monthly_ranking` hanya menghitung bulan berjalan. Setelah bulan berganti, bulan sebelumnya tidak dihitung lagi sehingga tidak pernah `FINALIZED` | `runner.py:192`, `status_for_period()` |
| B7 | P2 | Jumlah entri Apple Music ikut menghitung item tanpa atribut yang tidak disimpan | Uji stub: dilaporkan 1, tersimpan 0 |
| B8 | P2 | `youtube_retention` diblokir saat compliance dimatikan, sehingga data lama tidak terhapus | `runner.py`, `requires_youtube_compliance` |

B1, B2, dan B7 belum pernah terjadi pada data nyata, karena ingestion Apple Music belum pernah berjalan.

### 6.2 Risiko

| ID | Risiko | Dampak |
| :--- | :--- | :--- |
| R1 | Komponen Spotify 50% tidak punya sumber data di Web API | Ranking utama tidak bisa terbentuk walaupun credential diperbaiki |
| R2 | Barcode fisik bisa berbeda dari UPC digital | Sedikit entri chart yang tertaut ke katalog |
| R3 | Bila `spotify_snapshot` diaktifkan, sampai 741 baris `UNAVAILABLE` ditulis per hari dan run tetap `succeeded` | Database membesar tanpa manfaat, dan status menyesatkan |
| R4 | Data YouTube mentah dihapus pada umur 30 hari | Untuk bulan 31 hari, snapshot awal hilang sebelum bulan difinalkan |
| R5 | Job berstatus `skipped` atau `blocked` keluar dengan kode 0 | Cron terlihat sukses walaupun tidak ada yang dikerjakan |
| R6 | Tanggal snapshot memakai UTC, bukan waktu Korea | Tanggal chart bisa bergeser satu hari |
| R7 | Tidak ada pipeline CI di repository | Regresi hanya tertangkap bila test dijalankan manual |

## 7. Daftar Pengujian yang Belum Dilakukan

Dijalankan dalam audit ini, semuanya tanpa database dan tanpa jaringan:

- unit test backend: 92 lulus;
- test frontend: 61 lulus;
- mypy dan ruff: bersih;
- uji stub untuk B1, B2, dan B7.

Belum dilakukan:

| Pengujian | Alasan |
| :--- | :--- |
| Apple Music live: token, chart KR dan ID, pagination, UPC | Credential belum ada, dan audit melarang panggilan API |
| Spotify live: semua endpoint katalog | Credential salah |
| YouTube live: `videos.list` (statistik) | Compliance PENDING |
| Integration test backend dengan database | Menjalankan migrasi dan menulis ke database test. Terakhir lulus 15 Desember (196 test, termasuk unit) |
| Test ML dan end-to-end di browser | Di luar cakupan audit ini |
| Test untuk chart kosong, error database, dan item tanpa atribut | Belum ada di test suite |
| Test untuk anggota dengan beberapa peran | Belum ada di test suite |
| Job terjadwal di lingkungan nyata | Penjadwal belum ada |
| Pencocokan sampel katalog ke sumber resmi | Belum pernah dilakukan |

## 8. Prioritas Perbaikan

### P0: sebelum ingestion Apple Music pertama

| Item | Pelaksana |
| :--- | :--- |
| Perbaiki B1: jangan hapus snapshot bila chart kosong, dan catat sebagai kegagalan storefront | Implementasi |
| Perbaiki B2: tangkap error database per storefront dan selalu selesaikan run | Implementasi |
| Perbaiki `SPOTIFY_CLIENT_SECRET` di `.env` | Pemilik proyek |
| Siapkan credential Apple Music di `.env` | Pemilik proyek |
| Putuskan pengganti sinyal Spotify (R1) | Pemilik proyek |

### P1

- B3: gabungkan peran anggota menjadi satu baris per orang.
- B4: hentikan pemakaian `popularity` dan `followers`. Bagian ranking menunggu keputusan R1.
- B5: laporkan status Spotify yang akurat.
- B6: hitung ulang bulan sebelumnya setelah bulan berganti.
- Sediakan penjadwal untuk job yang sudah terbukti berjalan.
- Sediakan endpoint dan tampilan chart Apple Music, setelah data nyata tersedia.

### P2

- B7, B8, dan R3 sampai R7.
- Tinjau 6 channel YouTube yang dipakai bersama, 97 nama orang yang sama, dan 22 artis non-orang.
- Buat proses verifikasi metadata ke sumber resmi.

## 9. Rekomendasi Task Implementasi Berikutnya

Semua butir berstatus RECOMMENDATION dan belum dikerjakan.

1. **Perkuat ingestion Apple Music** (B1, B2, B7) beserta test-nya. Tidak membutuhkan credential.
2. **Perbaiki tampilan anggota grup** (B3) beserta test-nya. Berdampak langsung pada pengguna.
3. **Validasi live Apple Music** setelah credential tersedia: satu run untuk KR dan ID, lalu ukur tingkat kecocokan UPC. Hasilnya menentukan apakah ranking Apple Music layak dibuat.
4. **Sinkronisasi katalog Spotify** setelah secret diperbaiki, untuk gambar grup dan penautan 538 album kandidat.
5. **Bersihkan pemakaian popularity** (B4, B5) setelah keputusan sinyal Spotify.
6. **Penjadwal dan CI** (B6, R5, R7).

### Keputusan yang masih PENDING

- Pengganti sinyal Spotify dalam ranking 50/50.
- Persetujuan compliance YouTube.
- `RANKING_TIE_METHOD` dan `RANKING_MIN_COHORT_SIZE`.
- Peran Apple Music: bobot, agregasi bulanan, perlakuan KR dan ID, serta ranking terpisah atau digabung.
