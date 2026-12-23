# Backup PostgreSQL Lokal (Windows 11 + Docker Compose)

Panduan ini membuat backup database `kpop` dari container `kpop-postgres` dengan `pg_dump`. Uji restore ke lingkungan terisolasi ada di §10, dan pemulihan darurat di §11. Rencana tahapan ada di [LOCAL_MVP_COMPLETION_ROADMAP.md](LOCAL_MVP_COMPLETION_ROADMAP.md).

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
- Lagu yang tidak lagi ada di tracklist MusicBrainz dihapus (`backend/app/ingestion/resolution.py`). Penghapusan hanya terjadi bila tracklist sumber lengkap, yaitu setiap medium memuat track sebanyak `track-count`-nya. Bila tracklist tidak dikirim, tidak lengkap, atau kosong padahal album sudah punya lagu, lagu dan `track_count` tidak diubah, dan log mencatat peringatan `tracklist not applied` beserta alasannya. Setiap penghapusan lagu dicatat di log sebagai `songs removed`.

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

## 10. Uji Restore Terisolasi (Backup Restore Verification)

Uji ini membuktikan bahwa sebuah backup benar-benar bisa dipulihkan, tanpa menyentuh `kpop-postgres` atau database `kpop`. Restore dilakukan ke container sementara yang dibuang setelah uji.

### 10.1 Lingkungan

| Item | Nilai | Alasan |
| :--- | :--- | :--- |
| Container | `kpop-restore-test`, image `postgres:16-alpine` (16.16) | Terpisah dari `kpop-postgres`, dengan versi yang sama dengan sumber |
| Penyimpanan data | `tmpfs` | Tidak membuat volume Docker. Data hilang saat container dihapus |
| Port | `127.0.0.1:55433` saja | Hanya bisa diakses dari laptop ini, tidak dari jaringan |
| Folder backup | Di-mount *read-only* ke `/backup` | File backup tidak bisa berubah |
| Autentikasi | `trust`, tanpa password | Container hanya berumur beberapa menit dan hanya terjangkau dari loopback. Tidak ada secret yang dibuat atau disimpan |

### 10.2 Prosedur

Pastikan dulu nama container dan port belum dipakai:
```powershell
docker ps -a --filter name=kpop-restore-test --format "{{.Names}}"   # harus kosong
netstat -ano | findstr ":55433"                                       # tidak boleh ada LISTENING
```

Jalankan container sementara, lalu tunggu sampai inisialisasi image selesai. `pg_isready` sudah menjawab saat server sementara milik `initdb` berjalan, jadi tunggu pesan init selesai:
```powershell
$dir = Join-Path $env:USERPROFILE "kpop-backups"
docker run -d --name kpop-restore-test --label purpose=kpop-restore-test `
  -e POSTGRES_USER=kpop -e POSTGRES_DB=kpop_restore -e POSTGRES_HOST_AUTH_METHOD=trust `
  --mount type=tmpfs,destination=/var/lib/postgresql/data `
  -p 127.0.0.1:55433:5432 -v "${dir}:/backup:ro" postgres:16-alpine
for ($i = 0; $i -lt 30; $i++) {
  $log = docker logs kpop-restore-test 2>&1 | Out-String
  if ($log -match "PostgreSQL init process complete" -and ([regex]::Matches($log, "ready to accept connections").Count -ge 2)) { break }
  Start-Sleep 2
}
```

Restore. Ganti nama file sesuai backup yang diuji:
```powershell
docker exec kpop-restore-test pg_restore -U kpop -d kpop_restore --exit-on-error --single-transaction /backup/kpop_20261224-054437.dump
"exit code: $LASTEXITCODE"
```
`--exit-on-error` dan `--single-transaction` membuat restore gagal total, dengan exit code bukan 0, bila ada satu objek pun yang gagal. Tidak ada restore sebagian yang terlihat berhasil.

### 10.3 Validasi

Jalankan query yang sama ke sumber (read-only) dan ke hasil restore, lalu bandingkan hasilnya baris per baris:
- jumlah tabel;
- revision Alembic;
- jumlah constraint per jenis dan status validasinya;
- jumlah index;
- relasi yatim lagu–album, album–artis, dan membership–artis;
- untuk setiap tabel: jumlah baris dan fingerprint MD5 isinya (`md5(string_agg(t::text, '|' order by t::text))`).

Untuk sumber, pakai `docker exec -e PGOPTIONS="-c default_transaction_read_only=on" kpop-postgres psql -U kpop -d kpop ...`. Untuk hasil restore, pakai `docker exec kpop-restore-test psql -U kpop -d kpop_restore ...`.

Pemeriksaan aplikasi memakai `DATABASE_URL` sementara di sesi PowerShell saja. `.env` tidak diubah:
```powershell
cd backend
$env:DATABASE_URL = "postgresql+psycopg://kpop@127.0.0.1:55433/kpop_restore"
.\.venv\Scripts\kpop db-check
.\.venv\Scripts\alembic current
.\.venv\Scripts\alembic check
$env:DATABASE_URL = $null     # wajib: kembalikan ke database utama
```

### 10.4 Pembersihan

Hapus hanya container uji. Data `tmpfs` ikut hilang, dan tidak ada volume yang perlu dihapus:
```powershell
docker rm -f kpop-restore-test
```
Jangan menghapus `kpop-postgres`, volume `infra_kpop_pgdata`, atau file backup.

### 10.5 Hasil Uji (24 Des 2026)

Backup yang diuji: `kpop_20261224-054437.dump`. SHA-256 cocok dengan file `.sha256` sebelum dan sesudah uji.

| Pemeriksaan | Sumber (`kpop`) | Hasil restore (`kpop_restore`) |
| :--- | :--- | :--- |
| Exit code `pg_restore` | — | 0 (1,1 detik) |
| Tabel | 13 | 13 |
| Alembic | `0005` | `0005`. `alembic current` → `0005 (head)`, `alembic check` → tidak ada perbedaan skema |
| Constraint: check / foreign key / primary key / unique | 40 / 16 / 13 / 13, semua tervalidasi | Sama, semua tervalidasi |
| Index | 44 | 44 |
| Relasi yatim (lagu, album, membership) | 0 / 0 / 0 | 0 / 0 / 0 |
| `artists` | 2.222 | 2.222, MD5 sama |
| `albums` | 1.706 | 1.706, MD5 sama |
| `songs` | 11.951 | 11.951, MD5 sama |
| `artist_memberships` / `artist_label_relations` | 2.115 / 334 | Sama, MD5 sama |
| `ingestion_runs` / `alembic_version` | 12 / 1 | Sama, MD5 sama |
| Tabel lain (metrik, chart, ranking, penjualan, video) | 0 baris | 0 baris |

Hasilnya: semua 23 baris perbandingan identik, kecuali nama database.

Aplikasi juga dijalankan terhadap DB hasil restore:
- `kpop db-check` → `ok`;
- health `database: ok`;
- `/api/v1/groups` → 628 grup;
- `/api/v1/albums` → 1.706 album;
- detail grup → 200;
- compare 2 album → 200;
- detail album → jumlah lagu sama dengan `track_count`.

Setelah pembersihan:
- `kpop-restore-test` sudah tidak ada, jumlah volume Docker tetap sama, dan port 55433 tidak lagi LISTENING;
- query validasi pada database utama memberi hasil identik dengan sebelum uji;
- aplikasi kembali terhubung ke `kpop` (628 grup).

### 10.6 Batasan Uji

- Hanya satu backup yang diuji. Backup lain perlu diuji tersendiri, minimal setelah ada migration baru.
- Restore diuji ke database baru di container terpisah. Prosedur darurat §11, yaitu restore ke dalam `kpop-postgres` lalu mengganti nama database, **belum** pernah dijalankan.
- Fingerprint MD5 membandingkan isi baris sebagai teks. Uji ini tidak memeriksa statistik planner atau isi `kpop_test`.
- Backup per database tidak memuat role dan password PostgreSQL. Role `kpop` dibuat ulang oleh image Docker.

## 11. Pemulihan Darurat (belum diuji)

Gunakan prosedur ini bila database `kpop` rusak, atau isinya salah setelah sync. Prinsipnya: database lama **tidak dihapus**, hanya diganti nama, supaya masih bisa diperiksa atau dikembalikan.

1. Hentikan backend (`Ctrl+C`) dan frontend. Jangan jalankan sync.
2. Buat backup kondisi saat ini dengan §4, walaupun datanya rusak, supaya ada jejaknya.
3. Pilih backup terakhir yang lolos §5, lalu salin ke container:
   ```powershell
   $file = "kpop_YYYYMMDD-HHMMSS.dump"      # ganti dengan nama backup yang dipilih
   docker cp (Join-Path $env:USERPROFILE "kpop-backups\$file") "kpop-postgres:/tmp/$file"
   ```
4. Restore ke database **baru** di samping `kpop`:
   ```powershell
   docker exec kpop-postgres createdb -U kpop kpop_recovered
   docker exec kpop-postgres pg_restore -U kpop -d kpop_recovered --exit-on-error --single-transaction "/tmp/$file"
   "exit code: $LASTEXITCODE"
   ```
   Bila exit code bukan 0, berhenti. Database `kpop` belum disentuh.
5. Validasi `kpop_recovered` dengan query §10.3, lalu bandingkan dengan hasil uji backup tersebut.
6. Tukar database. Perintah ini dijalankan dari database `postgres` dan butuh tidak ada koneksi aktif ke `kpop`:
   ```powershell
   $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
   docker exec kpop-postgres psql -U kpop -d postgres -v ON_ERROR_STOP=1 -c "ALTER DATABASE kpop RENAME TO kpop_broken_$stamp" -c "ALTER DATABASE kpop_recovered RENAME TO kpop"
   docker exec kpop-postgres rm "/tmp/$file"
   ```
7. Jalankan `kpop db-check` dan `alembic current` dari folder `backend`, lalu nyalakan aplikasi (lihat [LOCAL_RUN_GUIDE.md](LOCAL_RUN_GUIDE.md)).

`kpop_broken_<tanggal>` tetap tersimpan di volume yang sama. Hapus hanya setelah yakin tidak dibutuhkan, dan hanya atas keputusan pemilik proyek.
