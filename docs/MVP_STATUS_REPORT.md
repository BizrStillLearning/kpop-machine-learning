# Laporan Status MVP

Tanggal: 23 Desember 2026. Basis: `main` di `12398bc` (setelah PR #13 dan #15).

Laporan ini mencatat yang benar-benar berjalan, dibuktikan dengan test dan pemeriksaan pada kode aktual. Rincian per sumber data ada di [`INTEGRATION_STATUS_AUDIT.md`](INTEGRATION_STATUS_AUDIT.md) dan [`SPOTIFY_FEASIBILITY_REPORT.md`](SPOTIFY_FEASIBILITY_REPORT.md).

## 1. Ringkasan

| Bagian | Status |
| :--- | :--- |
| Fondasi data dan katalog (MusicBrainz) | **Completed** |
| Album Comparison | **Partially Completed** |
| Top Albums This Month | **Blocked** dan **Pending Decision** |
| Album Sales Prediction | **Blocked** |
| Penjadwal | **Pending Decision** |
| Integrasi Apple Music (T1–T3) | **Completed**. T4 **Blocked** |

**MVP belum selesai.** Dua dari tiga fitur utama tidak bisa menampilkan hasil nyata tanpa sumber data yang legal dan keputusan pemilik proyek. Tidak ada fitur yang diisi data tiruan agar terlihat selesai.

## 2. Yang Dikerjakan pada Iterasi Ini

| PR | Isi | Validasi |
| :--- | :--- | :--- |
| #13 | Apple Music T2: run `partial` menjadi job `failed`. Daftar storefront kosong adalah error konfigurasi. Jumlah entri sama dengan baris tersimpan. Ada log akhir per storefront | 7 test baru, 5 di antaranya gagal pada kode lama |
| #14 | Apple Music T3: live test mengambil chart penuh dan melaporkan jumlah halaman, entri, ID ganda, serta % UPC | Unit test `chart_report`. Live test di-skip karena credential belum ada |
| #15 | Detail grup: satu orang ditampilkan satu kali per masa keanggotaan, dan jumlah member aktif dihitung per orang (B3) | 1 test baru yang gagal pada kode lama, plus assertion frontend |

**Hasil di `main` setelah ketiga PR:**
- Backend: 101 test non-DB dan 120 test DB lulus. `ruff` dan `mypy app` bersih.
- Frontend: 61 test lulus. `tsc --noEmit` bersih.
- Repository belum punya CI, jadi semua pemeriksaan dijalankan manual.

## 3. Status per Fitur

### 3.1 Fondasi data dan katalog — Completed

Katalog MusicBrainz ada di DB dan terbaca lewat API dan frontend:
- 2.222 artis, termasuk 628 grup;
- 2.115 keanggotaan;
- 1.706 album;
- 11.951 lagu.

Tidak ada relasi yatim dan tidak ada duplikat barcode atau ID. Masalah member ganda (B3) sudah diperbaiki di PR #15.

Satu catatan: katalog tidak diperbarui otomatis karena belum ada penjadwal (§3.5). Sinkronisasi terakhir 15 Desember.

### 3.2 Album Comparison — Partially Completed

**Berfungsi:**
- `POST /api/v1/albums/compare` untuk 2–4 album.
- Halaman `/compare`.
- Perbandingan metadata katalog: judul, artis, tanggal dan tipe rilis, jumlah track, cover, dan sumber.
- Data kosong ditampilkan sebagai "tidak tersedia", tidak pernah sebagai 0.

**Belum ada:** metrik engagement. Kolom Spotify selalu `null`, karena `popularity` sudah tidak tersedia di Spotify Web API. YouTube masih dikunci compliance.

Tindakan yang dibutuhkan sama dengan §3.3, yaitu sumber metrik yang legal.

### 3.3 Top Albums This Month — Blocked dan Pending Decision

**Yang sudah ada di kode:**
- Engine Percentile Rank dengan bobot 50% Spotify / 50% YouTube dan Complete Data Default.
- Ranking parsial berlabel `PARTIAL SCORE`.
- Job `monthly_ranking`, endpoint `GET /api/v1/rankings/monthly`, dan halaman ranking.
- Dokumentasi metodologi di `docs/PRD.md` §2.1, `docs/SYSTEM_ARCHITECTURE.md`, dan `docs/AGENTS.md` §1.

**Yang menghambat:**

| Penghambat | Penyebab | Dampak | Tindakan |
| :--- | :--- | :--- | :--- |
| Sinyal Spotify tidak ada | Spotify menghapus `popularity` dan `followers` (Feb 2026), dan tidak memulihkannya hingga changelog Des 2026 | Separuh bobot ranking tidak punya data. Ranking utama tidak mungkin terisi | **Pending Decision**, lihat §4 |
| YouTube dikunci | Compliance YouTube API Services belum disetujui (`YOUTUBE_COMPLIANCE_APPROVED=false`) | Separuh bobot lainnya tidak punya data. Pipeline snapshot YouTube dan pemetaan video ke album juga belum dibuat | Pemilik proyek meninjau dan menyetujui compliance secara tertulis |
| Keputusan ranking | `RANKING_TIE_METHOD`, `RANKING_MIN_COHORT_SIZE`, `RANKING_SPOTIFY_SIGNAL` belum diisi | Job `monthly_ranking` menolak berjalan | Pemilik proyek mengisi ketiganya. Rekomendasi sebelumnya: `average` dan `20`. `RANKING_SPOTIFY_SIGNAL` bergantung pada §4 |

**Sumber alternatif yang sudah diperiksa:**

| Sumber | Hasil | Status |
| :--- | :--- | :--- |
| Spotify Business tier | Butuh badan usaha terdaftar dan KYB. Tetap tidak memulihkan `popularity` | Tidak menyelesaikan masalah |
| Apple Music chart | Kode T1–T3 siap. Posisi chart adalah urutan, bukan jumlah stream. Apple Music bukan bagian dari bobot yang sudah dikonfirmasi | Blocked oleh credential dan T8. Peran dalam ranking: Pending Decision |
| Deezer API | Terms of Use (27 Okt 2026) membatasi pemakaian untuk keperluan "private, personal and non-commercial", dan menyatakan "not authorised to extract Content in order to make a separate database" | Tidak layak untuk snapshot yang disimpan |
| Last.fm API | Halaman API dan Terms tidak dapat dibaca otomatis (HTTP 402) | NOT VERIFIED. Pemilik proyek perlu membaca Terms sendiri |
| Circle Chart, Hanteo | Circle Chart melarang TDM dan ML tanpa izin (lihat Stage 3). Hanteo tidak punya API publik yang terdokumentasi | Hanya bisa lewat lisensi |

### 3.4 Album Sales Prediction — Blocked

**Yang sudah ada di kode:**
- Pipeline riset `ml/` untuk preprocessing, temporal split, training, dan evaluasi.
- Loader artefak dengan gate, checksum, dan versi skema.
- Endpoint `GET /api/v1/models/active` dan `POST /api/v1/predictions/sales`.
- Halaman prediksi dengan status `UNAVAILABLE`.

**Yang menghambat:**

| Penghambat | Penyebab | Dampak | Tindakan |
| :--- | :--- | :--- | :--- |
| Tidak ada dataset penjualan berlisensi | `sales_observations` kosong. Circle Chart melarang TDM dan ML tanpa izin. Stage 3 berstatus `NO-GO` | Model tidak bisa dilatih atau dievaluasi. Endpoint mengembalikan 503 `MODEL_UNAVAILABLE` | Pemilik proyek mendapatkan data penjualan berlisensi, lalu menyetujui manifest dataset (`approved_for_research`) |
| Data Spotify tidak boleh untuk training | Spotify Developer Terms IV.2.1.1 | Fitur Spotify tidak boleh masuk model | Tidak ada. Ini batasan tetap |

Metrik streaming tidak dipakai sebagai label penjualan, dan tidak ada data sintetis yang disajikan sebagai data asli.

### 3.5 Penjadwal — Pending Decision

Job sudah ada (`kpop jobs run <job>`) dan dikunci dengan advisory lock supaya tidak berjalan ganda. Yang belum ada:
- penyedia penjadwal: cron, Windows Task Scheduler, atau layanan hosting;
- isi `SCHEDULER_ENABLED_JOBS`;
- zona waktu snapshot.

**Recommendation:** jalankan `kpop jobs run musicbrainz_sync` lewat penjadwal OS di server yang sama dengan database. Ini satu-satunya job yang punya sumber data yang berfungsi saat ini.

### 3.6 Integrasi lain

| Integrasi | Status |
| :--- | :--- |
| MusicBrainz | WORKING |
| Spotify | NOT WORKING. `SPOTIFY_CLIENT_SECRET` sama dengan ID. Setelah diperbaiki pun, hanya metadata yang tersedia |
| YouTube | BLOCKED (kebijakan) |
| Apple Music | BLOCKED (credential dan T8) |

**Temuan baru:** Spotify Developer Terms IV.3.1.1 melarang menyimpan Spotify Content secara permanen atau menyusunnya menjadi database. Desain `spotify_snapshot` dan penyimpanan metadata Spotify perlu ditinjau. Statusnya **Pending Decision**.

## 4. Keputusan yang Dibutuhkan

| Keputusan | Recommendation | Konsekuensi |
| :--- | :--- | :--- |
| Pengganti porsi Spotify di ranking. Bobot 50/50 tidak bisa dihitung | Pemilik proyek memilih salah satu: (a) menunggu sumber metrik yang legal dan menampilkan ranking sebagai BLOCKED; (b) menyetujui sumber pengganti setelah Terms-nya ditinjau, dengan kandidat Last.fm (NOT VERIFIED) atau posisi chart Apple Music; (c) menyetujui ranking satu sumber sementara | (a) Fitur tetap kosong tetapi jujur. (b) Butuh ingestion baru dan perubahan metodologi. (c) Mengubah keputusan 50/50, jadi wajib persetujuan |
| Compliance YouTube | Pemilik proyek meninjau YouTube API Services Developer Policies untuk penyimpanan 30 hari dan derived metrics | Tanpa ini, YouTube tidak bisa masuk ranking dalam bentuk apa pun |
| Penyimpanan data Spotify | Tinjau Spotify Developer Terms IV.3.1.1 sebelum menjalankan `spotify_snapshot` atau `spotify_catalog_sync` | Mungkin perlu membatasi data Spotify yang disimpan |
| Dataset penjualan | Cari lisensi data penjualan (Circle Chart atau sumber lain) | Tanpa ini, Sales Prediction tetap `UNAVAILABLE` |
| Penyedia penjadwal | Penjadwal OS untuk `musicbrainz_sync` | Katalog diperbarui berkala |
| Credential | Perbaiki `SPOTIFY_CLIENT_SECRET`. Isi `APPLE_MUSIC_*` di `.env`, dan jangan kirim nilainya lewat chat | Membuka verifikasi live Spotify (metadata) dan Apple Music (T4) |

## 5. Klaim yang Tidak Dibuat

- Ranking tidak dinyatakan berfungsi, karena tidak ada satu pun baris metrik.
- Prediksi tidak dinyatakan berfungsi, karena belum ada model.
- Apple Music belum pernah dipanggil dengan credential asli.
- Test yang lulus memakai respons tiruan dan bukan bukti integrasi live.
