# Panduan Menjalankan Aplikasi Secara Lokal (Windows 11)

Panduan ini untuk penggunaan harian: dari laptop yang baru dinyalakan sampai aplikasi bisa dibuka di browser, lalu cara menghentikannya.

Semua perintah dijalankan di **PowerShell** dari root repo (`kpop-machine-learning`), kecuali bila disebut lain.

## 1. Gambaran Layanan

| Layanan | Port | Dijalankan dengan | Bergantung pada |
| :--- | :--- | :--- | :--- |
| PostgreSQL 16 (container `kpop-postgres`) | `5433` di host, `5432` di dalam container | Docker Desktop | Docker Desktop |
| Backend FastAPI | `8000` | `uvicorn` dari `backend\.venv` | PostgreSQL |
| Frontend Next.js | `3001` | `npm run dev` | Backend, dari browser |

Port `3000` **tidak** dipakai proyek ini. Di laptop pengembangan, port itu dipakai aplikasi lain (GOWA). Jangan hentikan aplikasi tersebut.

Data database tersimpan di volume Docker `infra_kpop_pgdata`. Docker Compose memberi prefix `infra` (nama folder `infra/`) pada nama `kpop_pgdata` di `infra/docker-compose.yml`. Volume ini tetap ada saat container dihentikan atau laptop dimatikan.

## 2. Prasyarat (sekali saja)

Langkah ini cukup dilakukan sekali. Rinciannya ada di [README.md](../README.md#menjalankan-aplikasi-secara-lokal-windows-11).

1. Pasang Python 3.11+, Node.js 20+, Docker Desktop, dan Git.
2. Buat virtual environment backend dan pasang dependency:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\pip install -e ".[dev]"
   .\.venv\Scripts\pip install -e ..\ml
   cd ..\frontend
   npm ci
   cd ..
   ```
3. Buat file `.env` di root repo sesuai daftar variabel di README (bagian *Environment Configuration*). File ini di-*gitignore*.
   - Isi nilai credential langsung di editor.
   - Jangan menempelkan nilainya ke chat, issue, log, screenshot, atau dokumentasi.
   - Aplikasi tetap berjalan tanpa credential Spotify, YouTube, atau Apple Music. Fitur yang membutuhkannya tampil sebagai tidak tersedia.
4. Buat container dan skema database:
   ```powershell
   docker compose -f infra/docker-compose.yml up -d
   cd backend
   .\.venv\Scripts\alembic upgrade head
   cd ..
   ```

`frontend\.env.local` opsional. Tanpa file ini, frontend memakai `http://localhost:8000` sebagai alamat backend.

## 3. Menjalankan dari Laptop Mati

Jalankan langkah berikut berurutan. Backend dan frontend masing-masing butuh satu jendela PowerShell yang tetap terbuka.

### Langkah 1 — Docker Desktop

Buka Docker Desktop dari menu Start, atau jalankan:
```powershell
Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
```
Tunggu sampai engine siap. Perintah berikut harus mencetak versi server, bukan error:
```powershell
docker version --format "{{.Server.Version}}"
```

### Langkah 2 — PostgreSQL

Container `kpop-postgres` **tidak** menyala otomatis (`restart: no`), jadi nyalakan setiap kali:
```powershell
docker compose -f infra/docker-compose.yml up -d
```
Periksa sampai statusnya `healthy`. Biasanya butuh beberapa detik:
```powershell
docker ps --filter name=kpop-postgres --format "{{.Names}} {{.Status}}"
```

### Langkah 3 — Backend (jendela PowerShell 1)

```powershell
cd backend
.\.venv\Scripts\alembic current      # harus "0005 (head)"; bila tidak, lihat Troubleshooting
.\.venv\Scripts\kpop db-check        # harus {"database": "ok"}
.\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Biarkan jendela ini terbuka. Backend siap bila muncul `Application startup complete`.

### Langkah 4 — Frontend (jendela PowerShell 2)

```powershell
cd frontend
npm run dev
```
Frontend siap bila muncul `Local: http://localhost:3001` dan `Ready`. Sebelum start, `npm run dev` memeriksa port 3001. Bila port itu terpakai, perintah berhenti dengan pesan error dan tidak pindah ke port lain.

### Langkah 5 — Buka aplikasi

Buka http://localhost:3001 di browser.

## 4. URL Lokal

| Layanan | URL |
| :--- | :--- |
| Frontend | http://localhost:3001 |
| Backend API | http://localhost:8000/api/v1 |
| Dokumentasi API (Swagger) | http://localhost:8000/docs |
| Health check | http://localhost:8000/api/v1/health |
| Status integrasi (tanpa nilai credential) | http://localhost:8000/api/v1/integrations/status |
| PostgreSQL | `localhost:5433`, database `kpop`, user `kpop` |

Daftar halaman frontend lengkap ada di README (bagian *Local Application URLs*).

## 5. Memeriksa Layanan

Jalankan dari jendela PowerShell ketiga:

```powershell
# PostgreSQL: harus "healthy"
docker ps --filter name=kpop-postgres --format "{{.Names}} {{.Status}}"

# Backend: harus diawali {"status":"ok","api":"ok","database":{"status":"ok"}
curl.exe -s http://localhost:8000/api/v1/health

# Frontend: harus 200
curl.exe -s -o NUL -w "%{http_code}`n" http://localhost:3001/

# Port yang sedang dipakai (3000 = GOWA, 3001 = frontend, 8000 = backend, 5433 = PostgreSQL)
netstat -ano | findstr "LISTENING" | findstr ":3000 :3001 :8000 :5433"
```

Port 5433 biasanya tampil beberapa kali dengan proses `com.docker.backend` dan `wslrelay`. Keduanya bagian dari Docker Desktop, jadi itu normal. Nama proses dapat dicek dengan `Get-Process -Id <PID>`.

Health check mengembalikan HTTP 503 dan `"status":"degraded"` bila backend berjalan tetapi database tidak bisa dihubungi.

Di browser, halaman http://localhost:3001/groups harus menampilkan jumlah grup, misalnya "628 grup ditemukan". Bila angka tampil, berarti frontend, backend, dan database terhubung.

## 6. Menghentikan Layanan

Urutannya kebalikan dari saat menyalakan:

1. **Frontend:** tekan `Ctrl+C` di jendela PowerShell 2.
2. **Backend:** tekan `Ctrl+C` di jendela PowerShell 1.
3. **PostgreSQL:**
   ```powershell
   docker compose -f infra/docker-compose.yml stop
   ```
4. **Docker Desktop** (opsional): keluar lewat ikon Docker di system tray → *Quit Docker Desktop*.

> **Jangan** menjalankan `docker compose down -v`, `docker volume rm`, atau `docker volume prune`. Perintah itu menghapus volume `infra_kpop_pgdata` beserta seluruh data katalog. `docker compose stop` aman. Data tetap ada dan dipakai lagi saat container dinyalakan.

## 7. Troubleshooting

| Gejala | Penyebab | Solusi |
| :--- | :--- | :--- |
| `error during connect: ... dockerDesktopLinuxEngine ... cannot find the file specified` | Docker Desktop belum berjalan | Jalankan Langkah 1, tunggu sampai `docker version` mencetak versi server |
| `docker ps` menampilkan `kpop-postgres` berstatus `Exited` | Container tidak menyala otomatis setelah restart | `docker compose -f infra/docker-compose.yml up -d` |
| `kpop db-check` → `{"database": "unavailable"}` atau health 503 | PostgreSQL mati atau belum `healthy`, atau `DATABASE_URL` salah | Periksa status container (Langkah 2). Port harus 5433. Lihat log dengan `docker logs kpop-postgres --tail 50` |
| `alembic current` tidak menampilkan `0005 (head)` | Ada migration baru setelah `git pull` | `.\.venv\Scripts\alembic upgrade head` dari folder `backend`. Jangan menjalankan `alembic downgrade` pada database berisi data |
| `Port 3001 is already in use by another program` | Dev server lama masih berjalan, atau program lain memakai 3001 | Cari pemakainya: `netstat -ano \| findstr :3001`, lalu `Get-Process -Id <PID>`. Bila itu `node.exe` dari folder proyek ini, tutup jendela terminal lamanya atau `Stop-Process -Id <PID>`. Jangan menghentikan program lain tanpa memeriksanya |
| `Another next dev server is already running` | Instance Next.js lain berjalan di folder `frontend` | Hentikan instance lama (lihat baris di atas), lalu jalankan `npm run dev` lagi |
| Port 8000 sudah dipakai | Backend lama masih berjalan | `netstat -ano \| findstr :8000`, periksa prosesnya dengan `Get-Process -Id <PID>`, lalu tutup terminal backend lama |
| Halaman menampilkan "Tidak dapat terhubung ke server API", atau browser melaporkan error CORS | Backend mati, atau origin frontend tidak diizinkan | Buka http://localhost:8000/api/v1/health. Pastikan `ALLOWED_ORIGINS` memuat `http://localhost:3001` (default bila variabel tidak diisi), lalu restart backend |
| `npm run start` gagal karena port 3000 terpakai | `npm run start` (mode produksi) memakai port bawaan Next.js, yaitu 3000, yang bentrok dengan GOWA | Untuk penggunaan lokal, pakai `npm run dev` |
| `'.\.venv\Scripts\...' is not recognized` | Perintah dijalankan dari folder yang salah, atau venv belum dibuat | Masuk ke folder `backend` dulu. Bila venv belum ada, lihat §2 |
| Spotify, YouTube, Apple Music, Top Albums, atau Prediksi tampil tidak tersedia | Perilaku yang benar: credential, compliance, atau dataset belum tersedia | Tidak perlu tindakan. Statusnya dijelaskan di [MVP_STATUS_REPORT.md](MVP_STATUS_REPORT.md) |

Backup database dijelaskan di [LOCAL_BACKUP_GUIDE.md](LOCAL_BACKUP_GUIDE.md). Panduan ini tidak mencakup sinkronisasi katalog maupun scheduler. Rencananya ada di [LOCAL_MVP_COMPLETION_ROADMAP.md](LOCAL_MVP_COMPLETION_ROADMAP.md).
