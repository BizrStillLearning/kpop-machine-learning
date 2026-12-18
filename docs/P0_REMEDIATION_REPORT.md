# Laporan Perbaikan P0: Ingestion Apple Music

Tanggal: 18 Desember 2026. Branch: `fix/apple-music-ingestion-integrity` (dari `main`, `736a585`).

Dasar: temuan B1 dan B2 di [POST_MERGE_INTEGRATION_AUDIT.md](POST_MERGE_INTEGRATION_AUDIT.md).

## 1. Ringkasan

Kedua bug kode P0 sudah diperbaiki, dan test-nya lulus dengan respons API tiruan. Ingestion Apple Music **belum pernah diuji ke API asli**, karena credential belum ada.

## 2. Bug dan Root Cause

### B1: chart kosong menghapus snapshot, tetapi run tercatat sukses

**Alur:**
1. Apple membalas HTTP 200 tanpa album, tanpa chart `most-played`, atau dengan item tanpa atribut.
2. `store_chart()` langsung menjalankan `DELETE` untuk storefront dan tanggal tersebut.
3. Tidak ada baris yang disimpan, lalu transaksi di-commit.
4. Tidak ada error yang dicatat, sehingga `RunStats.final_status()` menghasilkan `succeeded`.

**Root cause:** `store_chart()` tidak memeriksa apakah ada data pengganti sebelum menghapus data lama.

**Dampak:** hanya snapshot pada tanggal yang sama yang terhapus. Snapshot hari-hari sebelumnya tidak tersentuh.

### B2: error database menghentikan semua storefront dan meninggalkan run `running`

**Alur:**
1. Penyimpanan satu storefront gagal di database, misalnya karena nilai terlalu panjang.
2. SQLAlchemy melempar `SQLAlchemyError`, yang bukan turunan `AppError`.
3. `run()` hanya menangkap `AppError`, sehingga error keluar dari loop.
4. Storefront berikutnya tidak diproses, dan `tracker.finish()` tidak pernah dipanggil.

**Root cause:** pipeline Apple Music tidak mengikuti pola penanganan error yang sudah dipakai pipeline Spotify dan MusicBrainz.

## 3. File yang Diubah

| File | Perubahan |
| :--- | :--- |
| `backend/app/ingestion/apple_music_charts.py` | Perbaikan B1 dan B2 |
| `backend/tests/integration/test_apple_music_charts.py` | Regression test |
| `docs/INTEGRATIONS.md` | Satu aturan penyimpanan baru: chart kosong adalah kegagalan |
| `docs/P0_REMEDIATION_REPORT.md` | Laporan ini |

`docs/POST_MERGE_INTEGRATION_AUDIT.md` berasal dari task audit sebelumnya dan tidak diubah di sini.

## 4. Perbaikan

**B1.** `store_chart()` menolak chart tanpa satu pun album yang bisa disimpan, sebelum `DELETE` dijalankan. Storefront itu dicatat gagal dan snapshot lama tetap ada.

**B2.** `run()` menangkap `AppError`, `ValueError`, dan `SQLAlchemyError` per storefront, lalu melanjutkan ke storefront berikutnya. Transaksi storefront yang gagal dibatalkan seluruhnya, termasuk `DELETE`-nya. Error lain yang tidak terduga menutup run sebagai `failed`, lalu tetap diteruskan ke pemanggil.

**Status ingestion sekarang:**

| Kondisi | Status run |
| :--- | :--- |
| Semua storefront tersimpan | `succeeded` |
| Sebagian gagal, termasuk karena chart kosong atau error database | `partial` |
| Semua gagal | `failed` |
| Error tidak terduga | `failed`, error diteruskan |

## 5. Regression Tests

| Test | Yang dibuktikan |
| :--- | :--- |
| `test_empty_chart_keeps_the_snapshot_and_is_a_failure` (3 variasi: tanpa data, tanpa chart, tanpa atribut) | Snapshot KR tetap utuh, ID tetap tersimpan, status `partial`. Bila hanya KR, status `failed` |
| `test_database_error_is_isolated_and_rolls_back_only_its_storefront` | Error PostgreSQL nyata di KR tidak menghapus snapshot KR dan tidak menghentikan ID. Run selesai sebagai `partial` |
| `test_unexpected_error_finishes_the_run_as_failed_and_is_raised` | Run tidak tertinggal `running` |

Kelima kasus **gagal pada kode lama** dan lulus setelah perbaikan.

## 6. Hasil Pengujian Aktual

| Pemeriksaan | Hasil |
| :--- | :--- |
| Test ingestion Apple Music | 9 lulus (4 lama, 5 baru) |
| Test backend tanpa database | 92 lulus |
| Test backend dengan database, termasuk 9 test di atas | 94 lulus |
| Ruff check, ruff format, mypy | Bersih |

**Tidak dijalankan:**

- `tests/integration/test_schema.py` (15 test), karena memeriksa hasil migration dan task ini melarang menjalankan migration. Model dan migration tidak diubah.
- Test `live` dan `e2e` (17 test), karena panggilan API eksternal dilarang.
- Test frontend, karena tidak ada perubahan frontend.

**Cara menjalankan test database:** fixture test biasanya menjalankan migration. Pada run ini langkah itu diganti sementara dengan pembuatan tabel dari model, lewat plugin di luar repository. Hanya `kpop_test`, database sekali pakai untuk test, yang ditulis. Database utama `kpop` tidak berubah: revisi `0005`, 1.706 album, 0 entri chart, dan 12 run.

## 7. Dampak terhadap Integrasi Lain

- **Spotify dan MusicBrainz:** kode tidak diubah, dan test-nya lulus. Keduanya sudah menangani error database per item.
- **Job dan CLI:** tidak diubah. Status `failed` tetap menghasilkan kegagalan job dan kode keluar 1.
- **Ranking:** tidak membaca `chart_entries`. Bobot Spotify 50% / YouTube 50% tidak berubah.

## 8. Risiko yang Masih Tersisa

| Risiko | Keterangan |
| :--- | :--- |
| Chart terpotong | Bila halaman kedua kosong, halaman pertama tetap disimpan dan bisa mengganti snapshot yang lebih lengkap pada hari yang sama. Kode belum bisa membedakannya dari akhir daftar. Perlu dilihat dari respons API asli |
| Jumlah entri (B7, P2) | Item tanpa atribut masih ikut terhitung bila bercampur dengan item valid. Tidak diperbaiki karena di luar cakupan |
| Database mati total atau proses dihentikan paksa | Run tetap bisa tertinggal `running`, karena status akhir tidak bisa ditulis. Berlaku untuk semua pipeline |
| Perilaku API asli | Token, pagination, dan field `upc` hanya teruji dengan respons tiruan |

## 9. Status Kesiapan Apple Music Ingestion

**Kode siap untuk uji live pertama. Ingestion masih BLOCKED oleh credential.**

| Syarat | Status |
| :--- | :--- |
| Bug B1 dan B2 diperbaiki dan diuji | Selesai |
| `APPLE_MUSIC_TEAM_ID`, `APPLE_MUSIC_KEY_ID`, `APPLE_MUSIC_PRIVATE_KEY_PATH` terisi | Menunggu pemilik proyek |
| Uji live chart KR dan ID | Belum dilakukan |

Butir P0 lain dalam laporan audit bukan perbaikan kode dan masih menunggu pemilik proyek: `SPOTIFY_CLIENT_SECRET` yang benar dan keputusan pengganti sinyal Spotify.
