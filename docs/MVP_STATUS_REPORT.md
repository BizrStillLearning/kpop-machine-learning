# Laporan Status MVP

Tanggal: 23 Desember 2026. Basis: `main` di `eac05fa` (setelah PR #17 dan #18).

Laporan ini mencatat yang benar-benar berjalan, dibuktikan dengan test dan pemeriksaan pada kode aktual. Rincian per sumber data ada di:
- [`INTEGRATION_STATUS_AUDIT.md`](INTEGRATION_STATUS_AUDIT.md);
- [`SPOTIFY_FEASIBILITY_REPORT.md`](SPOTIFY_FEASIBILITY_REPORT.md);
- [`YOUTUBE_COMPLIANCE_AUDIT.md`](YOUTUBE_COMPLIANCE_AUDIT.md).

**Keputusan pemilik proyek yang berlaku (`CONFIRMED`):**
- Ranking utama Top Albums This Month tetap memakai bobot 50% Spotify dan 50% YouTube. Bobot tidak diubah tanpa persetujuan.
- Ranking utama tetap BLOCKED sampai kedua sumber memenuhi syarat ketersediaan dan compliance.
- Spotify tidak diganti otomatis dengan Last.fm, Apple Music, atau Deezer. Sumber alternatif hanya diteliti.
- Posisi chart Apple Music bukan jumlah streaming.
- Data Spotify tidak dipakai untuk training ML dan tidak disimpan permanen bila bertentangan dengan Terms.
- Metrik YouTube tidak dipakai untuk ranking sebelum compliance terbukti.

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
| #17 | Status Spotify melaporkan `MISSING`, `INVALID`, `UNVERIFIED`, atau `CONFIGURED` tanpa membuka nilai credential (B5). Job `spotify_catalog_sync` dan `spotify_snapshot`, beserta perintah CLI-nya, diblokir karena Terms IV.3.1.1 | 6 test baru, 4 di antaranya gagal pada kode lama |
| #18 | Album Comparison: total durasi album dari tracklist MusicBrainz. Nilainya `null` bila tracklist tidak lengkap | 3 test baru (backend dan frontend). Test backend gagal pada kode lama |

**Hasil di `main` setelah PR #18:**
- Backend: 103 test non-DB dan 123 test DB lulus. `ruff` dan `mypy app` bersih.
- Frontend: 63 test lulus. `tsc --noEmit`, `eslint`, dan `prettier` bersih.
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
- Perbandingan metadata katalog: judul, artis, tanggal dan tipe rilis, jumlah track, total durasi, cover, dan sumber.
- Total durasi hanya ditampilkan bila semua lagu punya durasi dan tracklist cocok dengan jumlah track. Jumlah sebagian tidak pernah ditampilkan sebagai total (PR #18). Durasi MusicBrainz tersedia untuk 11.590 dari 11.951 lagu.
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
| YouTube dikunci | Compliance belum disetujui (`YOUTUBE_COMPLIANCE_APPROVED=false`). Developer Policies Guide hanya mengizinkan *derived metrics* bagi developer yang sudah diaudit (sejak 1 Juni 2026), dan melarang menggabungkan data YouTube dengan data lain. Lihat `YOUTUBE_COMPLIANCE_AUDIT.md` | Separuh bobot lainnya tidak punya data. Pipeline snapshot dan pemetaan video ke album juga belum dibuat | Pemilik proyek mengajukan audit compliance YouTube dan mendapat izin tertulis untuk derived metrics dan penggabungan data |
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

**Hasil pencarian dataset (23 Desember 2026):**

| Sumber | Hasil |
| :--- | :--- |
| Circle Chart | Melarang "unauthorized use for AI/ML training or text and data mining (TDM)". Lisensi hanya lewat formulir kemitraan "차트제휴신청" |
| Hanteo | Tidak punya API publik. Hanya formulir kemitraan |
| Zenodo, data.go.kr | Tidak ditemukan dataset penjualan album K-pop dengan lisensi terbuka |
| Kaggle | Halaman tidak dapat dibaca otomatis. NOT VERIFIED |

Kesimpulan: belum ada dataset yang bisa dipakai. Status tetap **Blocked**. Metrik streaming tidak dipakai sebagai label penjualan, dan tidak ada data sintetis yang disajikan sebagai data asli.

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
| Spotify | NOT WORKING. Status integrasi kini melaporkan `INVALID` karena `SPOTIFY_CLIENT_SECRET` sama dengan ID. Setelah diperbaiki pun, hanya metadata yang tersedia |
| YouTube | BLOCKED (kebijakan). Tidak ada data YouTube tersimpan |
| Apple Music | BLOCKED (credential dan T8) |

Spotify Developer Terms IV.3.1.1 melarang menyimpan Spotify Content secara permanen atau menyusunnya menjadi database. Sejak PR #17, job `spotify_catalog_sync` dan `spotify_snapshot` selalu `BLOCKED`, termasuk bila dimasukkan ke `SCHEDULER_ENABLED_JOBS`. Belum pernah ada run Spotify, jadi tidak ada data Spotify tersimpan yang perlu dihapus. ID Spotify yang ada di katalog berasal dari URL relation MusicBrainz, bukan dari Spotify API. Penyimpanan Spotify tetap **Pending Decision**.

## 4. Keputusan yang Dibutuhkan

| Keputusan | Recommendation | Konsekuensi |
| :--- | :--- | :--- |
| Sinyal Spotify untuk ranking. Bobot 50/50 tetap berlaku, tetapi porsi Spotify tidak bisa dihitung | Pemilik proyek sudah memilih: ranking tetap BLOCKED dan Spotify tidak diganti otomatis. Sumber pengganti hanya bisa dipakai setelah Terms dari sumber resmi diperiksa, hak pakai dan simpan dikonfirmasi, metrik diverifikasi, dan kecocokannya dengan metodologi dianalisis | Fitur tetap kosong tetapi jujur |
| Compliance YouTube | Pemilik proyek membaca langsung Developer Policies III.E.4 dan Developer Policies Guide, lalu mengajukan audit compliance bila YouTube tetap dipakai | Tanpa audit dan izin tertulis, YouTube tidak bisa masuk ranking. Bila penggabungan data tidak diizinkan, bobot 50/50 tidak bisa dipakai dan perubahan bobot butuh keputusan pemilik proyek |
| Penyimpanan data Spotify | Job penyimpanan sudah diblokir (PR #17). Pemilik proyek meninjau Terms IV.3.1.1 untuk menentukan apakah ada data Spotify yang boleh disimpan | Tanpa keputusan ini, Spotify hanya bisa dibaca live |
| Dataset penjualan | Cari lisensi data penjualan (Circle Chart atau sumber lain) | Tanpa ini, Sales Prediction tetap `UNAVAILABLE` |
| Penyedia penjadwal | Penjadwal OS untuk `musicbrainz_sync` | Katalog diperbarui berkala |
| Credential | Perbaiki `SPOTIFY_CLIENT_SECRET`. Isi `APPLE_MUSIC_*` di `.env`, dan jangan kirim nilainya lewat chat | Membuka verifikasi live Spotify (metadata) dan Apple Music (T4) |

## 5. Klaim yang Tidak Dibuat

- Ranking tidak dinyatakan berfungsi, karena tidak ada satu pun baris metrik.
- Prediksi tidak dinyatakan berfungsi, karena belum ada model.
- Apple Music belum pernah dipanggil dengan credential asli.
- Test yang lulus memakai respons tiruan dan bukan bukti integrasi live.
