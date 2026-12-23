# Backup PostgreSQL Lokal (Windows 11 + Docker Compose)

Panduan ini membuat backup database `kpop` dari container `kpop-postgres` dengan `pg_dump`. Restore **tidak** dibahas di sini. Uji restore dikerjakan sebagai tahap terpisah. Rencana tahapan ada di [LOCAL_MVP_COMPLETION_ROADMAP.md](LOCAL_MVP_COMPLETION_ROADMAP.md).

**Kapan backup wajib dibuat:** sebelum menjalankan `catalog_sync`, `album_catalog_sync`, `kpop ingest catalog`, atau `kpop ingest albums`. Sinkronisasi katalog dapat menghapus data lokal yang tidak lagi ada di MusicBrainz (lihat §7).

Semua perintah dijalankan di **PowerShell**.

## 1. Konfigurasi Aktual

| Item | Nilai | Sumber |
| :--- | :--- | :--- |
| Container | `kpop-postgres`, image `postgres:16-alpine` | `infra/docker-compose.yml` |
| Database dan user | `kpop` / `kpop` | `infra/docker-compose.yml` |
| Volume data | `infra_kpop_pgdata`, di-mount ke `/var/lib/postgresql/data` | `docker inspect kpop-postgres` |
| Versi `pg_dump` di container | 16.16, sama dengan versi server | `docker exec kpop-postgres pg_dump --version` |
| Ukuran database (24 Des 2026) | sekitar 14 MB | `pg_database_size('kpop')` |

`pg_dump` dijalankan **di dalam container**, jadi tidak perlu memasang PostgreSQL di Windows, dan versinya selalu cocok dengan server. Perintah di dalam container memakai koneksi socket lokal, jadi tidak perlu password.

Database `kpop_test` tidak perlu di-backup, karena isinya dibuat ulang oleh test.

## 2. Prasyarat dan Pemeriksaan

1. Docker Desktop berjalan, dan `kpop-postgres` berstatus `healthy`. Lihat Langkah 1–2 di [LOCAL_RUN_GUIDE.md](LOCAL_RUN_GUIDE.md).
   ```powershell
   docker ps --filter name=kpop-postgres --format "{{.Names}} {{.Status}}"
   ```
2. Database dapat dibaca:
   ```powershell
   docker exec kpop-postgres psql -U kpop -d kpop -At -c "select count(*) from albums"
   ```
3. Tidak ada sync yang sedang berjalan. Backup yang diambil saat sync berjalan tetap konsisten, karena `pg_dump` memakai satu snapshot transaksi. Hanya saja isinya berasal dari kondisi sebelum sync selesai.

## 3. Format dan Lokasi

**Format:** custom (`--format=custom`, ekstensi `.dump`).
- File terkompresi (gzip).
- Isinya bisa diperiksa dengan `pg_restore --list` tanpa melakukan restore.
- Nantinya bisa di-restore per tabel bila perlu.

Format SQL teks tidak dipakai. Ukurannya lebih besar, dan PowerShell 5.1 merusak data biner maupun encoding bila output `pg_dump` dialihkan dengan `>`. Karena itu, file dibuat di dalam container lalu disalin dengan `docker cp`.

**Lokasi:** `%USERPROFILE%\kpop-backups`, misalnya `C:\Users\<nama>\kpop-backups`.
- Di luar folder repo, jadi tidak bisa ikut ter-commit.
- Di luar folder OneDrive, jadi tidak ikut tersinkron ke cloud.

**Nama file:** `kpop_YYYYMMDD-HHMMSS.dump`, memakai waktu lokal saat backup dibuat. Setiap backup punya file checksum `kpop_YYYYMMDD-HHMMSS.dump.sha256` di sebelahnya.

## 4. Membuat Backup

Salin seluruh blok berikut ke PowerShell. Blok ini berhenti dengan pesan error bila ada langkah yang gagal.

```powershell
$ErrorActionPreference = "Stop"
$dir = Join-Path $env:USERPROFILE "kpop-backups"
New-Item -ItemType Directory -Force $dir | Out-Null
$name = "kpop_$(Get-Date -Format 'yyyyMMdd-HHmmss').dump"

# 1) Buat dump di dalam container (hanya membaca database)
docker exec kpop-postgres pg_dump -U kpop -d kpop --format=custom --file="/tmp/$name"
if ($LASTEXITCODE -ne 0) { throw "pg_dump gagal" }

# 2) Salin ke Windows, lalu bandingkan checksum
docker cp "kpop-postgres:/tmp/$name" (Join-Path $dir $name)
if ($LASTEXITCODE -ne 0) { throw "docker cp gagal" }
$inside = (docker exec kpop-postgres sha256sum "/tmp/$name").Split(" ")[0]
$hash = (Get-FileHash (Join-Path $dir $name) -Algorithm SHA256).Hash.ToLower()
if ($hash -ne $inside) { throw "checksum berbeda: salinan rusak" }
"$hash  $name" | Out-File -Encoding ascii (Join-Path $dir "$name.sha256")

# 3) Hapus file sementara di container (hanya file dump yang baru dibuat)
docker exec kpop-postgres rm "/tmp/$name"

Get-Item (Join-Path $dir $name) | Select-Object FullName, Length, LastWriteTime
```

File sementara ada di `/tmp` container, bukan di volume data, jadi menghapusnya tidak menyentuh database.

## 5. Memverifikasi Backup

Jalankan setelah setiap backup. Pemeriksaan ini membaca file di Windows lewat container sementara yang di-mount *read-only*, jadi `kpop-postgres` dan databasenya tidak disentuh.

```powershell
$dir = Join-Path $env:USERPROFILE "kpop-backups"
$f = Get-ChildItem $dir -Filter "kpop_*.dump" | Sort-Object LastWriteTime -Descending | Select-Object -First 1

# a) File ada dan tidak kosong
"$($f.Name): $($f.Length) byte"

# b) Checksum cocok dengan file .sha256
(Get-Content "$($f.FullName).sha256").Split(" ")[0] -eq (Get-FileHash $f.FullName -Algorithm SHA256).Hash.ToLower()

# c) File dapat dibaca pg_restore, dan semua tabel punya data
$list = docker run --rm -v "${dir}:/backup:ro" postgres:16-alpine pg_restore --list "/backup/$($f.Name)"
"exit code: $LASTEXITCODE"
"tabel dengan data: " + ($list | Where-Object { $_ -match ' TABLE DATA public ' }).Count
```

Hasil yang benar:
- Ukuran lebih dari 0 byte. Pada 24 Des 2026, ukurannya sekitar 1,3 MB.
- Checksum `True`.
- `exit code: 0`.
- `tabel dengan data: 13`, sesuai skema Alembic `0005`. Angka ini berubah bila migration menambah atau menghapus tabel.

Bila salah satu gagal, anggap backup tidak valid dan buat ulang. Jangan menjalankan sync sebelum ada backup yang lolos pemeriksaan.

## 6. Melihat Daftar Backup

```powershell
Get-ChildItem (Join-Path $env:USERPROFILE "kpop-backups") -Filter "kpop_*.dump" |
  Sort-Object LastWriteTime -Descending |
  Select-Object Name, @{n="MB";e={[math]::Round($_.Length/1MB,2)}}, LastWriteTime
```

## 7. Mengapa Backup Dibutuhkan Sebelum Sync

Sinkronisasi katalog menjadikan MusicBrainz sebagai sumber kebenaran:
- Membership grup dan relasi label setiap grup dihapus, lalu ditulis ulang dari data terbaru (`backend/app/ingestion/catalog_pipeline.py`).
- Lagu yang tidak lagi ada di tracklist MusicBrainz dihapus (`backend/app/ingestion/resolution.py`).

Perubahan oleh editor MusicBrainz, termasuk kesalahan, langsung tercermin di DB lokal. Backup adalah satu-satunya cara mengembalikan data sebelumnya.

## 8. Retensi dan Pengamanan

**Retensi:**
- Simpan minimal **5 backup terbaru**.
- Selalu simpan backup terakhir sebelum setiap sync, sampai sync berikutnya terbukti benar.
- Hapus backup lama hanya secara manual, dan hanya bila sudah ada backup yang lebih baru yang lolos §5. Jangan pernah menghapus satu-satunya backup yang valid.
- Database berukuran sekitar 14 MB dan backup sekitar 1,3 MB, jadi menyimpan banyak backup tidak membebani disk.

**Pengamanan:**
- Database tidak menyimpan credential. Pemeriksaan pada 24 Des 2026 tidak menemukan kolom bernama secret, token, password, API key, atau private key. `pg_dump` per database juga tidak menyertakan password role PostgreSQL.
- Isi backup tetap data proyek. Jangan meng-commit-nya ke Git, mengunggahnya ke tempat publik, atau melampirkannya di issue atau chat.
- Jangan memindahkan folder backup ke dalam repo. Bila folder dipindah ke OneDrive atau layanan cloud lain, file akan ikut tersinkron ke luar laptop.
- Untuk perlindungan terhadap kerusakan disk laptop, salin backup ke drive eksternal secara berkala.

## 9. Catatan Uji Pertama

| Item | Hasil (24 Des 2026, 05.44 waktu lokal) |
| :--- | :--- |
| File | `%USERPROFILE%\kpop-backups\kpop_20261224-054437.dump` |
| Ukuran | 1.370.320 byte (1,31 MB) |
| Waktu proses | 2,3 detik |
| Checksum container dan salinan Windows | Cocok (SHA-256 `837992113e61…`) |
| `pg_restore --list` | Exit code 0. Format CUSTOM, kompresi gzip, `dbname: kpop`, versi 16.16. 86 entri TOC, 13 tabel dengan data |
| Database sumber | Tidak berubah. Jumlah baris dan `max(updated_at)` dari tabel utama identik sebelum dan sesudah backup. Alembic tetap `0005` |
