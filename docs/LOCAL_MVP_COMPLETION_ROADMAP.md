# Roadmap Penyelesaian MVP Lokal

Tanggal: 24 Desember 2026. Basis: `main` di `07a7fe4`, working tree bersih, sama dengan `origin/main`.

**Keputusan:** proyek dijalankan lokal di laptop Windows 11. Belum ada deployment atau hosting. Roadmap ini tidak memuat konfigurasi deployment, cloud, atau CI/CD produksi.

Semua isi di bawah diverifikasi terhadap kode dan DB aktual pada tanggal di atas. Rincian kebijakan dan sumber data ada di `MVP_STATUS_REPORT.md` dan `YOUTUBE_COMPLIANCE_AUDIT.md`.

## 1. Kondisi Lokal

| Komponen | Hasil pemeriksaan |
| :--- | :--- |
| Docker | Docker Desktop mati saat audit dimulai, lalu dinyalakan. `kpop-postgres` berstatus `Exited` dan `restart=no`, jadi harus dinyalakan manual setiap kali |
| PostgreSQL | Port `5433` ke `5432`. Database `kpop` dan `kpop_test`. Volume aktual bernama `infra_kpop_pgdata`: nama `kpop_pgdata` di `infra/docker-compose.yml` diberi prefix nama project compose `infra` |
| Alembic | Revision DB `0005` sama dengan `alembic heads` (`0005 (head)`). Tidak ada migration tertunda |
| Data katalog | 2.222 artis, 1.706 album, 11.951 lagu. Sync terakhir 15 Desember |
| Data metrik | `external_platform_metrics`, `chart_entries`, `sales_observations`, `ranking_runs`, `album_videos`: semuanya 0 baris |
| Dataset ML | `ml/data/` kosong. Hanya ada `ml/configs/manifest.template.json` |
| Model ML | Tidak ada artefak (`ml/artifacts/` tidak ada, tidak ada `*.joblib`). `ML_MODEL_*_PATH` tidak diisi |
| Konfigurasi | `.env` tidak mengisi `SCHEDULER_ENABLED_JOBS`, `RANKING_*`, `YOUTUBE_COMPLIANCE_APPROVED`, maupun `APPLE_MUSIC_*`. `SPOTIFY_CLIENT_SECRET` sama dengan ID (status `INVALID`) |
| Port | 3000 dipakai GOWA. Script `npm run dev` terkunci ke `-p 3000`, jadi selalu gagal di laptop ini. `ALLOWED_ORIGINS` sudah memuat `localhost:3001`. Port 8000 dan 3001 bebas |
| Test | Backend 103 non-DB dan 123 DB lulus. ML 51 lulus. Frontend 63 lulus. `ruff`, `mypy app`, `tsc --noEmit`, dan `eslint` bersih |

## 2. Status Fitur

| Fitur | Status | Bukti |
| :--- | :--- | :--- |
| Album Comparison (metadata katalog) | **Completed** | API dan UI, termasuk total durasi. Diverifikasi di browser pada 23 Desember |
| Album Comparison (metrik Spotify dan YouTube) | **Blocked** | Spotify tidak lagi menyediakan `popularity`. YouTube dikunci compliance |
| Top Albums This Month | **Blocked** dan **Pending Decision** | Engine, job, API, dan UI ada. Data metrik 0 baris. Kebijakan YouTube melarang menggabungkan data YouTube dengan data lain, jadi bobot 50/50 yang sudah dikonfirmasi tidak dapat diizinkan lewat audit |
| Album Sales Prediction | **Blocked** | Pipeline ML, loader, endpoint, dan UI ada. Tidak ada dataset penjualan berlisensi, jadi tidak ada model |
| Penyegaran katalog | **Pending Decision** | Job ada. Belum dijadwalkan, dan `SCHEDULER_ENABLED_JOBS` kosong |

**Catatan Top Albums:** dengan keputusan 50/50 yang berlaku, fitur ini tidak dapat diselesaikan secara legal, berapa pun usaha teknisnya. Tanpa keputusan baru, statusnya tetap Blocked.

## 3. Bisa Dikerjakan Sekarang

Tidak butuh credential, sumber data baru, atau izin eksternal. Urutan berdasarkan dependency dan manfaat.

| # | Pekerjaan | Manfaat | Status |
| :--- | :--- | :--- | :--- |
| L1 | Port dev frontend: ubah script `dev` dari `-p 3000` ke `-p 3001` dan perbarui README. `ALLOWED_ORIGINS` sudah siap | `npm run dev` bisa langsung dipakai di laptop ini | **Completed**. Default `ALLOWED_ORIGINS` backend ikut menjadi `http://localhost:3001` |
| L2 | Panduan start lokal: urutan Docker Desktop, `docker start kpop-postgres`, backend `:8000`, frontend `:3001`. Termasuk nama volume aktual | Mengurangi kegagalan start, karena container tidak auto-restart | **Completed**: [`LOCAL_RUN_GUIDE.md`](LOCAL_RUN_GUIDE.md) |
| L3 | Backup sebelum sync: perintah `pg_dump` ke file di luar repo, didokumentasikan sebagai langkah wajib sebelum `catalog_sync` dan `album_catalog_sync` | Sync bersifat mirror dan dapat menghapus baris (§4) | **Completed**: [`LOCAL_BACKUP_GUIDE.md`](LOCAL_BACKUP_GUIDE.md) |
| L4 | Album Comparison: baris "Spotify popularity" dan "Followers artis" serta kartu grafiknya selalu kosong sejak Spotify menghapus kedua field (Feb 2026). Disclaimer dari backend berbahasa Inggris di UI berbahasa Indonesia | Tampilan lebih jujur dan konsisten | **Pending Decision**: menyembunyikan metrik Spotify menyentuh spesifikasi produk |

**Backup Restore Verification** (milestone terpisah, di luar penomoran L): **Completed**. Backup dari L3 di-restore ke container sementara yang terisolasi, dan isinya identik dengan sumber. Lihat [`LOCAL_BACKUP_GUIDE.md`](LOCAL_BACKUP_GUIDE.md) §10. Prosedur pemulihan darurat (§11) belum diuji.

## 4. Scheduler Lokal: `catalog_sync` dan `album_catalog_sync`

**Kebutuhan:** katalog terakhir disegarkan 15 Desember, dan rilis baru tidak masuk tanpa sync. Run sebelumnya memakan waktu sekitar 11–12 menit (`catalog_sync`) dan 15–45 menit (`album_catalog_sync`).

**Pengaman yang sudah ada di kode:**
- Job hanya berjalan bila namanya tercantum di `SCHEDULER_ENABLED_JOBS`. Bila tidak, statusnya `skipped`.
- PostgreSQL advisory lock mencegah run ganda.
- `--dry-run` untuk `catalog_sync` hanya menampilkan query, tanpa request ke MusicBrainz dan tanpa menulis ke DB. Gerbang `SCHEDULER_ENABLED_JOBS` dicek lebih dulu, jadi dry-run pun berstatus `skipped` selama job belum tercantum di `.env`.
- Satu record yang gagal tidak membatalkan seluruh run. Contoh: run 14 Desember berstatus `partial` karena satu artis mendapat HTTP 503 dari MusicBrainz.
- `MUSICBRAINZ_USER_AGENT` sudah diisi.

**Risiko yang perlu diketahui:**
- Sync mengikuti MusicBrainz sebagai sumber kebenaran:
  - membership dan relasi label setiap grup dihapus lalu ditulis ulang (`catalog_pipeline.py:245`, `:260`);
  - lagu yang tidak ada lagi di tracklist dihapus (`resolution.py:189`).

  Perubahan editor MusicBrainz langsung tercermin di DB lokal. Karena itu L3 (backup) harus selesai sebelum penjadwalan.
- Laptop harus menyala, dan Docker serta `kpop-postgres` harus berjalan. Bila tidak, job gagal (exit code `1`).
- Dua run gagal dengan HTTP 400 pada 14 Desember, sebelum run yang berhasil. Penyebabnya tidak tercatat lebih rinci dari `ExternalAPIError: musicbrainz: HTTP 400`.

**Recommendation:** jalankan manual dulu satu kali, setelah backup. Bila hasilnya benar, daftarkan Windows Task Scheduler mingguan. Mengubah `.env` dan memasang task butuh persetujuan pemilik proyek.

## 5. Butuh Sumber Data, Credential, atau Izin

| Pekerjaan | Penghambat | Pemilik tindakan | Status |
| :--- | :--- | :--- | :--- |
| Ranking utama 50/50 | Kebijakan YouTube melarang penggabungan data. Spotify tidak punya sinyal popularitas | Pemilik proyek: tetap 50/50 (Blocked) atau ubah metodologi | **Pending Decision** |
| Keputusan `RANKING_TIE_METHOD`, `RANKING_MIN_COHORT_SIZE`, `RANKING_SPOTIFY_SIGNAL` | Belum diisi | Pemilik proyek | **Pending Decision** |
| Sales Prediction | Tidak ada dataset penjualan berlisensi | Pemilik proyek: kemitraan Circle Chart, Hanteo, atau penyedia lain | **Blocked** |
| Metadata Spotify live | `SPOTIFY_CLIENT_SECRET` salah. Penyimpanan diblokir Terms IV.3.1.1 | Pemilik proyek: perbaiki secret di `.env` | **Blocked** |
| Apple Music T4 | `APPLE_MUSIC_*` belum diisi | Pemilik proyek | **Blocked** |

## 6. Task Pertama yang Direkomendasikan

**L1: port dev frontend ke 3001.**
- Perubahannya satu baris di `frontend/package.json` dan satu bagian README.
- Tidak menyentuh DB, credential, atau keputusan produk.
- Langsung memperbaiki kegagalan nyata: `npm run dev` selalu gagal di laptop ini karena GOWA memakai port 3000.

Setelah itu, L2 dan L3. Keduanya prasyarat sebelum sync katalog dijalankan atau dijadwalkan.
