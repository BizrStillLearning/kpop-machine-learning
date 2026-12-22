# Integrasi Data Eksternal: Spotify, YouTube, Apple Music

Audit 15 Desember 2026 (branch `feature/apple-music-integration`). Status di bawah adalah hasil pengujian nyata, bukan berdasarkan adanya file adapter atau konfigurasi saja.

## 1. Ringkasan Status

| Platform | Konfigurasi | Autentikasi | Data aktual diambil & disimpan | Status |
| :--- | :--- | :--- | :--- | :--- |
| Spotify | Terisi, tetapi **salah** | Gagal (HTTP 400 `invalid_client`) | Tidak ada (0 baris metrik) | `BROKEN_CONFIG` |
| YouTube | API key valid | Berhasil (live test) | Tidak ada, sengaja: compliance PENDING | `DISABLED_PENDING_COMPLIANCE` |
| Apple Music | Belum ada credential | Belum dapat diuji | Tidak ada (0 baris `chart_entries`) | `NOT_CONFIGURED` (kode siap) |

## 2. Spotify

**Penyebab HTTP 400 `invalid_client`:** nilai `SPOTIFY_CLIENT_SECRET` di `.env` **sama persis** dengan `SPOTIFY_CLIENT_ID`. Client ID tersalin ke kedua field. Format kedua nilai sudah benar (32 karakter heksadesimal, tanpa spasi atau tanda kutip). Jadi masalahnya ada di isi konfigurasi, bukan di kode.

- **Perbaikan oleh pemilik:** salin *Client Secret* dari Spotify Developer Dashboard ke `SPOTIFY_CLIENT_SECRET` di `.env`. Jangan kirim nilainya lewat chat.
- **Perlindungan baru:** `SpotifyTokenManager` kini menolak konfigurasi ini sebelum mengirim request apa pun, dengan pesan `SPOTIFY_CLIENT_SECRET equals SPOTIFY_CLIENT_ID`.
- **Token:** Client Credentials Flow dengan cache di memori. Token diperbarui 60 detik sebelum kedaluwarsa, dan request diulang satu kali bila mendapat 401.
- **Endpoint yang masih tersedia** (changelog Spotify Februari 2026): `GET /albums/{id}`, `GET /albums/{id}/tracks`, `GET /artists/{id}`, `GET /artists/{id}/albums`, `GET /search` (sekarang maksimal `limit` 10). Adapter hanya memakai endpoint satu objek. Endpoint ini belum bisa diuji live karena credential salah.
- **Field yang dihapus Spotify (Februari 2026):**
  - Album: `popularity`, `label`, `available_markets`, `album_group`, `external_ids`.
  - Artist: `popularity`, `followers`.
  - Track: `popularity`, `external_ids`, `available_markets`, `linked_from`.
- **Yang dipulihkan:**
  - `external_ids` pada album dan track (Maret 2026).
  - `label`, `available_markets`, dan `album_group` untuk tier Personal (Desember 2026).
- **Masih dihapus:** semua `popularity` dan `followers`.
- **Dampak:** sinyal `popularity` yang dipakai bobot Spotify 50% **tidak tersedia lagi** dari Web API. Memperbaiki credential tidak akan memunculkan metrik popularity. Kode menyimpan nilai ini sebagai `NULL` dengan status `UNAVAILABLE`, tidak pernah 0.
- **Alternatif metrik:** tidak ada metrik engagement album di Spotify Web API yang dapat diakses sesuai kebijakan. Spotify Charts dan Spotify for Artists tidak punya API publik, dan scraping melanggar ketentuan layanan. Ini menjadi keputusan PENDING (§5).

## 3. YouTube

- `YOUTUBE_API_KEY` terisi dan valid. Live test `test_youtube_live_channel_lookup` lulus: lookup channel dan daftar upload, 2 unit kuota.
- **Alasan `DISABLED_PENDING_COMPLIANCE`:** penyimpanan dan penampilan data YouTube API (termasuk skor turunan) memerlukan keputusan tertulis pemilik proyek setelah tinjauan YouTube API Services Policies. Keputusan itu belum ada, sehingga `YOUTUBE_COMPLIANCE_APPROVED=false` dan tidak diubah.
- **Pemetaan video ke album belum diimplementasikan.** Tidak ada kode yang membuat baris `album_videos`, dan job `youtube_snapshot` diblokir (`not implemented`). Akibatnya `album_videos` = 0 dan metrik YouTube = 0.
- Statistik video publik (`videos.list?part=statistics`) tidak diuji live dalam audit ini, karena hasilnya memang tidak boleh disimpan selama compliance PENDING.

## 4. Apple Music (baru)

**Endpoint:** `GET https://api.music.apple.com/v1/catalog/{storefront}/charts?types=albums&chart=most-played&limit=200`. Sumber: dokumentasi resmi Apple Music API, halaman *Get Catalog Charts*.
- `limit`: default 20, maksimal 200.
- Pagination memakai `next` (path relatif, misalnya `...&offset=200`). Klien mengikuti `next` sampai `APPLE_MUSIC_MAX_PAGES` halaman. Bila `next` masih ada setelah batas itu, atau halaman lanjutan tidak memuat chart, storefront dicatat gagal dan snapshot lama dipertahankan. Untuk error HTTP, `error_summary` juga memuat kode error Apple bila tersedia.
- Respons: `results.albums[]` berisi `{chart, name, data[], href?, next?}`. Posisi chart = urutan dalam `data` (*popularity-ordered*).
- Field album yang disimpan:
  - `id` (ID album Apple Music)
  - `attributes.name` (judul)
  - `artistName`
  - `releaseDate` (tanggal penuh; tanggal yang hanya berisi tahun disimpan `NULL`)
  - `artwork.url` (template `{w}x{h}`, disimpan 600×600)
  - `upc`

**Developer token:** JWT ES256.
- Header: `alg: ES256`, `kid` = Key ID.
- Klaim: `iss` = Team ID, `iat`, dan `exp` (dipakai 12 jam; batas Apple 15.777.000 detik).
- Dikirim sebagai `Authorization: Bearer <token>`. Tidak memerlukan Music-User-Token untuk data katalog.
- Token dibuat di backend saja. Private key dibaca dari file dan tidak pernah dikirim ke frontend.

**Konfigurasi (`.env`, backend saja):**

| Variabel | Arti |
| :--- | :--- |
| `APPLE_MUSIC_TEAM_ID` | Team ID Apple Developer (10 karakter) |
| `APPLE_MUSIC_KEY_ID` | Key ID dari MusicKit private key (10 karakter) |
| `APPLE_MUSIC_PRIVATE_KEY_PATH` | Path absolut ke file `AuthKey_XXXX.p8` **di luar repo** (`*.p8` di-ignore Git) |
| `APPLE_MUSIC_STOREFRONTS` | Default `kr,id` (Korea Selatan, Indonesia) |
| `APPLE_MUSIC_CHART_LIMIT` | Default `200` (maksimal 200 per halaman) |
| `APPLE_MUSIC_MAX_PAGES` | Default `5` (batas pengaman paging) |

Langkah mendapatkan credential: buka Apple Developer Program, lalu *Certificates, Identifiers & Profiles* → *Keys* → buat key dengan layanan **Media Services (MusicKit)**. Unduh file `.p8` (hanya bisa sekali) dan catat Key ID serta Team ID. Membutuhkan keanggotaan Apple Developer Program berbayar.

**Menjalankan:**
```powershell
cd backend
.\.venv\Scripts\kpop ingest apple-music-charts               # storefront dari APPLE_MUSIC_STOREFRONTS
.\.venv\Scripts\kpop ingest apple-music-charts --storefront kr
.\.venv\Scripts\kpop jobs run apple_music_charts             # butuh 'apple_music_charts' di SCHEDULER_ENABLED_JOBS
.\.venv\Scripts\pytest tests/live -m live -k apple_music -s   # chart KR & ID penuh, tanpa DB; cetak halaman, entri, ID ganda, % UPC (skip bila belum dikonfigurasi)
```

**Aturan penyimpanan:**
- Satu `ingestion_runs` per eksekusi (`source_name='apple_music'`), sehingga histori dapat ditelusuri.
- Setiap storefront disimpan dalam transaksinya sendiri. Kegagalan satu storefront tidak menghentikan storefront lain (status run `partial`). Job `apple_music_charts` melaporkan `failed` bila ada storefront yang gagal, tetapi data storefront yang berhasil tetap tersimpan. `APPLE_MUSIC_STOREFRONTS` yang kosong adalah error konfigurasi.
- Idempoten per hari: baris `(platform, storefront, chart_type, chart, snapshot_date)` diganti seluruhnya bila dijalankan ulang di hari yang sama. Hari sebelumnya tetap tersimpan sebagai histori.
- Chart tanpa album yang bisa disimpan dicatat sebagai kegagalan storefront. Snapshot yang sudah ada tidak dihapus.
- Pemetaan ke album katalog **hanya** lewat UPC yang sama persis dengan `albums.barcode` (UPC-A dan EAN-13 dengan nol di depan dianggap sama). Bila ada lebih dari satu kandidat, album tidak ditautkan. Judul tidak pernah dipakai untuk mencocokkan, dan metadata album tidak pernah diubah dari data chart.
- **Posisi chart adalah urutan popularitas, bukan jumlah streaming.**

## 5. Evaluasi Ranking Engine dengan Apple Music (REKOMENDASI, belum diterapkan)

Bobot Spotify 50% dan YouTube 50% **tidak diubah**. Apple Music **tidak** dimasukkan ke ranking. Semua keputusan berikut berstatus **PENDING** sampai disetujui pemilik proyek.

1. **Apakah sebanding?** Tidak langsung.
   - Posisi chart adalah data ordinal (urutan) dan terpotong: hanya Top-N per storefront yang terlihat.
   - Metrik engagement YouTube (Δ views) adalah data rasio, dan bisa tersedia untuk semua album yang tertaut.
   - Album yang tidak masuk chart bukan berarti "nilai 0" dan bukan "data hilang". Album itu berada di bawah ambang Top-N. Status ini harus diperlakukan sebagai kategori sendiri.
2. **Normalisasi posisi (usulan):** konsisten dengan Percentile Rank, ubah posisi menjadi persentil di dalam chart per storefront per hari: `p = (N − posisi + 1) / N × 100` (N = jumlah entri chart hari itu). Sinyal bulanan: rata-rata `p` pada hari album tercatat di chart, dilaporkan bersama `days_on_chart`. Rumus agregasi bulanan PENDING.
3. **Storefront KR dan ID:** hitung terpisah, jangan gabungkan posisi mentah. Opsi yang perlu diputuskan:
   - (a) hanya KR sebagai pasar inti K-pop;
   - (b) rata-rata persentil KR dan ID dengan bobot sama;
   - (c) dua sinyal terpisah.
4. **Bias cakupan negara:** chart ID berisi banyak rilisan non-K-pop, sehingga album K-pop jarang muncul. Hanya album yang tertaut UPC ke katalog yang boleh dibandingkan. Cakupan (jumlah album katalog yang muncul per storefront) harus dilaporkan sebelum dipakai.
5. **Menggabungkan dengan engagement:** jangan langsung. Rekomendasi: buat dulu **ranking Apple Music terpisah** (per storefront, per bulan), kumpulkan data minimal 2–3 bulan, lalu ukur korelasinya dengan sinyal lain sebelum memutuskan bobot.
6. **Masalah lebih mendasar:** sinyal Spotify (popularity) sudah tidak tersedia (§2), dan YouTube masih PENDING. Main Ranking (Complete Data Default: Spotify + YouTube) saat ini **tidak bisa terbentuk sama sekali**, termasuk setelah credential Spotify diperbaiki. Perlu keputusan pemilik: pengganti sinyal Spotify, atau revisi definisi ranking.

**Keputusan PENDING:**
- `RANKING_TIE_METHOD`
- `RANKING_MIN_COHORT_SIZE`
- `RANKING_SPOTIFY_SIGNAL` (sekarang juga: pengganti popularity)
- Persetujuan compliance YouTube
- Bobot Apple Music
- Rumus agregasi bulanan chart
- Perlakuan storefront KR/ID
- Ranking Apple Music terpisah, ya atau tidak

## 6. Pengujian

| Uji | Jenis | Hasil |
| :--- | :--- | :--- |
| Spotify credential guard (ID = secret) | unit | lulus |
| Spotify live (`test_spotify_live_artist_and_albums`) | live | **gagal**: `SPOTIFY_CLIENT_SECRET equals SPOTIFY_CLIENT_ID` (konfigurasi) |
| YouTube live (channel + upload list) | live | lulus |
| Apple Music token ES256 (`kid`, `iss`, `iat`, `exp` ≤ 6 bulan), key salah/hilang | unit | lulus |
| Apple Music chart: parameter request, paging `next`, batas halaman, 429 retry, 401 renew, 500, payload salah | unit (mock HTTP) | lulus |
| Apple Music KR/ID live | live | **skip**: credential belum ada |
| Penyimpanan per storefront, link UPC saja (judul sama tidak ditautkan), metadata tidak berubah | integrasi DB | lulus |
| Idempotensi per hari dan histori antar-hari | integrasi DB | lulus |
| Satu storefront gagal tidak menghentikan yang lain, semua gagal → `failed` | integrasi DB | lulus |
