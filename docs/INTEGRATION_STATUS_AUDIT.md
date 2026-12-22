# Audit Status Integrasi Sumber Data

Tanggal: 23 Desember 2026. Basis: `main` di `757b620` (PR #14). Audit ini hanya membaca. Kode, konfigurasi, database, dan keputusan produk tidak diubah. Tidak ada ingestion yang dijalankan.

Nilai credential tidak ditampilkan. Konfigurasi hanya diperiksa sebagai ada atau tidak ada.

## 1. Ringkasan

| Sumber | Status | Alasan utama |
| :--- | :--- | :--- |
| MusicBrainz | **WORKING** | Katalog lengkap masuk dan terbaca lewat API. Belum dijadwalkan; sinkronisasi terakhir 15 Desember |
| Spotify | **NOT WORKING** | Autentikasi gagal karena `SPOTIFY_CLIENT_SECRET` sama dengan `SPOTIFY_CLIENT_ID`. Belum pernah ada snapshot. Sinyal `popularity` yang dipakai kode sudah dihapus Spotify |
| YouTube Data API | **BLOCKED** (kebijakan) | Client bekerja dalam live test, tetapi seluruh fitur dikunci sampai compliance disetujui. Tidak ada data tersimpan |
| Apple Music | **BLOCKED** (credential) | T1, T2, dan T3 sudah di `main` (T2 merged lewat PR #13 setelah audit ini). Credential belum ada, jadi belum pernah ada panggilan live dan tidak ada data |

Satu-satunya data yang tersedia di database adalah katalog dari MusicBrainz. Belum ada satu pun baris metrik, chart, ranking, atau penjualan.

## 2. Bukti Umum

**Pemeriksaan otomatis pada `757b620`:**

| Pemeriksaan | Hasil |
| :--- | :--- |
| Test non-DB | 101 lulus |
| Test DB (`kpop_test`) | 112 lulus |
| Jumlah test | 230, termasuk 4 test live |

**Live test terakhir** (22 Desember, sesi yang sama):

| Test | Hasil |
| :--- | :--- |
| YouTube | Lulus (2 unit kuota) |
| Spotify | `ConfigurationError: SPOTIFY_CLIENT_SECRET equals SPOTIFY_CLIENT_ID`. Request tidak terkirim |
| Apple Music | Di-skip: `APPLE_MUSIC_* not set` |

**Konfigurasi** (dibaca dari `Settings`, nilai tidak ditampilkan):

| Variabel | Kondisi |
| :--- | :--- |
| `MUSICBRAINZ_USER_AGENT` | Ada |
| `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET` | Ada, tetapi nilainya sama persis (panjang 32 dan 32) |
| `YOUTUBE_API_KEY` | Ada |
| `YOUTUBE_COMPLIANCE_APPROVED` | `false` |
| `APPLE_MUSIC_TEAM_ID`, `APPLE_MUSIC_KEY_ID`, `APPLE_MUSIC_PRIVATE_KEY_PATH` | Tidak ada |
| `SCHEDULER_ENABLED_JOBS` | Kosong |
| `RANKING_TIE_METHOD`, `RANKING_MIN_COHORT_SIZE`, `RANKING_SPOTIFY_SIGNAL` | Belum diisi |
| `ML_MODEL_*_PATH` | Belum diisi |

**Database `kpop`** (query dengan `default_transaction_read_only=on`):

| Tabel | Jumlah |
| :--- | ---: |
| `artists` | 2.222 (628 grup, 1.572 orang, 16 karakter, 6 tanpa tipe) |
| `artist_memberships` | 2.115 |
| `albums` | 1.706 (semua punya MBID; 1.241 punya barcode; 741 punya ID Spotify; 0 punya ID Apple) |
| `songs` | 11.951 |
| `album_videos` | 0 |
| `external_platform_metrics` | 0 |
| `chart_entries` | 0 |
| `sales_observations` | 0 |
| `ranking_runs` dan `monthly_rankings` | 0 |

**Riwayat `ingestion_runs`:** hanya ada run MusicBrainz, yaitu 9 `succeeded`, 1 `partial`, dan 2 `failed`. Tidak ada run Spotify, YouTube, atau Apple Music.

**Penjadwal:** tidak ada cron, workflow, atau konfigurasi penjadwal di repository. Folder `.github` tidak ada, dan `SCHEDULER_ENABLED_JOBS` kosong. Semua ingestion selama ini dijalankan manual. Repository juga belum punya CI.

## 3. MusicBrainz — WORKING

| Aspek | Kondisi | Bukti |
| :--- | :--- | :--- |
| Client dan autentikasi | Tidak butuh key. `User-Agent` wajib ada dan dicek | `app/integrations/musicbrainz.py:44` |
| Rate limit | Maksimal 1 request per detik. Response 503 menunda limiter | `MinIntervalRateLimiter`, `musicbrainz.py:4-5` |
| Retry | 503, 429, dan 5xx di-retry dengan backoff | `app/integrations/http.py` `send_with_retry` |
| Ingestion | 9 run berhasil dengan API asli, terakhir 15 Des 2026 12:32 UTC | `ingestion_runs` |
| Data masuk dan terbaca | `GET /api/v1/albums` dan `POST /api/v1/albums/compare` mengembalikan 200 dari data asli | TestClient dengan sesi DB read-only |
| Relasi | 0 album tanpa artis, 0 lagu tanpa album. 361 grup punya album. Semua 1.706 album punya lagu | Query |
| Duplikat | 0 barcode ganda, 0 ID Spotify ganda, 0 album ganda (judul, artis, dan tanggal sama) | Query |
| Test | Unit adapter dan katalog, serta integration `test_catalog`, `test_album_catalog`, `test_ingestion` | Termasuk dalam suite di atas |
| Kebijakan | Data inti MusicBrainz berlisensi CC0. Batas 1 request per detik dipatuhi | Kode di atas |

**Run yang gagal:**
- 14 Des: dua run `failed` dengan `musicbrainz: HTTP 400`.
- 14 Des: satu run `partial` karena satu artis kena `HTTP 503`.

Run berhasil sesudahnya menutupi kedua kasus itu. Penyebab HTTP 400 tidak tercatat lebih rinci (NOT VERIFIED).

**Kekurangan:**
- Katalog tidak diperbarui otomatis karena tidak ada penjadwal. Data terakhir dari 15 Desember.
- 23 pasangan grup dan anggota punya lebih dari satu baris keanggotaan, dengan total 26 baris tambahan (contohnya anggota yang keluar lalu kembali). Ini data yang benar. Halaman detail grup dulu menghitung baris, bukan orang (B3). **Diperbaiki setelah audit ini lewat PR #15:** relasi dengan orang dan periode yang sama sekarang digabung.

## 4. Spotify — NOT WORKING

| Aspek | Kondisi | Bukti |
| :--- | :--- | :--- |
| Penyebab gagal autentikasi | Nilai `SPOTIFY_CLIENT_SECRET` sama dengan `SPOTIFY_CLIENT_ID`. Pada 15 Des Spotify mengembalikan `400 invalid_client`. Sekarang guard di kode menolak sebelum request dikirim | `app/integrations/spotify.py:48`, live test 22 Des, pemeriksaan konfigurasi hari ini |
| Client | Client Credentials Flow, retry, dan penanganan 429 ada. Belum pernah lulus dengan credential asli | `app/integrations/spotify.py` |
| ID Spotify di katalog | 554 artis dan 741 album punya ID Spotify. Asalnya URL relation MusicBrainz, **bukan** dari Spotify API, karena tidak ada satu pun run Spotify | `musicbrainz_pipeline.py:64,106` dan `ingestion_runs` |
| Snapshot | 0 baris di `external_platform_metrics` | Query |
| Status integrasi | `GET /api/v1/integrations/status` melaporkan Spotify `CONFIGURED` walaupun credential tidak valid. Sebabnya, status hanya mengecek variabelnya terisi (temuan B5) | `app/services/integration_status.py:76` |
| Duplikat | 0 ID Spotify ganda | Query |

**Field `popularity` masih dipakai kode di banyak tempat:**
- `spotify_pipeline.py:109-120`: menyimpan `popularity`. Bila kosong, nilainya `NULL` dan baris ditandai `UNAVAILABLE`. Tidak pernah diisi 0.
- `services/catalog.py:57,104`: pengurutan album dan perbandingan album.
- `services/ranking.py:95`: `load_spotify_signals`.
- `api/v1/albums.py:29`: opsi `sort_by=spotify_popularity`.

Kode sendiri mencatat bahwa `popularity` dan `followers` dihapus dari Web API pada Februari 2026 (`app/schemas/external/spotify.py:3`). Kalau itu benar untuk akun proyek ini, Spotify snapshot hanya akan menghasilkan baris `UNAVAILABLE`. Akibatnya ranking tidak punya sinyal Spotify. Hal ini belum bisa dicek terhadap API asli selama credential salah (**NOT VERIFIED**).

Pengganti `popularity` tidak dibuat. Itu keputusan `RANKING_SPOTIFY_SIGNAL`, yang masih PENDING.

## 5. YouTube Data API — BLOCKED (kebijakan)

| Aspek | Kondisi | Bukti |
| :--- | :--- | :--- |
| Client | Bekerja. `channels.list` dan `playlistItems.list` lulus dalam live test 22 Des | `tests/live/test_live_apis.py`, `app/integrations/youtube.py` |
| Kunci compliance | Client menolak dibuat tanpa `compliance_approved=True`. Halaman grup mengembalikan `DISABLED_PENDING_COMPLIANCE` | `youtube.py:121-132`, `services/youtube_live.py:55` |
| Job | `youtube_snapshot` selalu `BLOCKED` karena penyimpanan belum diimplementasikan. `youtube_retention` diblokir selama compliance off | `app/jobs/runner.py:244,274` |
| Kuota | `QuotaBudget` per proses. Error kuota dipisahkan (`QUOTA_EXCEEDED`) | `youtube.py:161`, `youtube_live.py` |
| Data tersimpan | 0 (`album_videos` 0, metrik YouTube 0) | Query |
| Test | Ada test unit dan integration untuk penguncian job dan retention. Ada 1 live test | Suite di atas |

**Pemetaan video ke album: belum ada.**
- Tabel `album_videos` ada, tetapi tidak ada kode aplikasi yang membuat barisnya (`AlbumVideo(` hanya muncul di model).
- Fitur live hanya menampilkan upload terbaru dari channel grup. Channel itu diambil dari URL relation MusicBrainz.
- Video yang ditampilkan disaring hanya berdasarkan `snippet.channel_id` yang sama dengan channel tertaut (`youtube_live.py:98`). Tidak ada penilaian apakah sebuah video itu MV resmi, dan tidak ada pencocokan video dengan album.

**Kepatuhan:**
- Kebijakan proyek di `AGENTS.md` §2.6 dan §5.1: data mentah YouTube harus punya status dan retensi 30 hari, dan flag compliance hanya boleh diaktifkan lewat keputusan tertulis pemilik proyek.
- Statistik YouTube tidak disimpan dan tidak dipakai untuk skor. Ini sesuai kebijakan.
- Ranking 50% Spotify / 50% YouTube membutuhkan data YouTube. Selama compliance PENDING, ranking utama (Complete Data Default) pasti kosong.

## 6. Apple Music — BLOCKED (credential)

| Task | Status | Bukti |
| :--- | :--- | :--- |
| T1 Kelengkapan chart | Merged (PR #12, `6001daa`) | Chart terpotong dan halaman lanjutan tanpa chart membuat storefront gagal. Kode error Apple tercatat |
| T2 Status dan log | Merged setelah audit ini (PR #13) | Run `partial` membuat job `failed`. Daftar storefront kosong adalah error konfigurasi. Jumlah entri sama dengan baris tersimpan |
| T3 Live test chart penuh | Merged (PR #14, `8da6404`) | `test_apple_music_live_full_album_chart` mencetak jumlah halaman, entri, ID ganda, dan % UPC. Saat ini di-skip |
| T4 Live validation | **BLOCKED** | `APPLE_MUSIC_TEAM_ID`, `APPLE_MUSIC_KEY_ID`, dan `APPLE_MUSIC_PRIVATE_KEY_PATH` belum ada. `integrations/status` melaporkan `NOT_CONFIGURED` |
| T8 Ketentuan Apple | PENDING (pemilik proyek) | Belum ditinjau |

**Data:** 0 entri chart, 0 album dengan ID Apple, 0 run.

Peluang kecocokan chart dengan katalog: 1.241 dari 1.706 album (73%) punya barcode. Itu batas atas, karena barcode fisik bisa berbeda dengan UPC digital.

Posisi chart Apple adalah urutan popularitas, **bukan** jumlah stream. Hal ini tercatat di `app/ingestion/apple_music_charts.py` dan `docs/INTEGRATIONS.md`.

## 7. Perbandingan

| Aspek | MusicBrainz | Spotify | YouTube | Apple Music |
| :--- | :--- | :--- | :--- | :--- |
| Status | WORKING | NOT WORKING | BLOCKED (kebijakan) | BLOCKED (credential) |
| Client dan autentikasi | Bekerja | Credential salah | Bekerja (live test) | Belum diuji live |
| Ingestion pernah sukses | Ya, 9 run | Tidak pernah | Tidak ada pipeline | Tidak pernah |
| Data di DB | Katalog lengkap | Hanya ID dari MusicBrainz | 0 | 0 |
| Retry dan rate limit | Ada, 1 req/detik | Ada | Ada, plus kuota | Ada |
| Penjadwal | Tidak ada | Tidak ada | BLOCKED | Tidak ada |
| Test unit dan integration | Ada, lulus | Ada, lulus | Ada, lulus | Ada, lulus |
| Live test | Tidak ada khusus (ingestion asli sudah berhasil) | Gagal (konfigurasi) | Lulus | Di-skip |
| Hambatan | Tidak ada | Pemilik memperbaiki secret, lalu `RANKING_SPOTIFY_SIGNAL` | Persetujuan compliance | Credential dan T8 |

## 8. Jawaban

**1. Sumber yang benar-benar berfungsi.** Hanya MusicBrainz. Client YouTube berfungsi secara teknis, tetapi fiturnya dikunci, jadi belum menghasilkan data.

**2. Sumber yang masih perlu implementasi.**
- YouTube: pipeline penyimpanan dan pemetaan video ke album. Keduanya baru boleh dikerjakan setelah compliance disetujui.
- Apple Music: merge T2, lalu T5 (penautan ulang), T6 (penjadwalan harian), dan T7 (pembaca data).
- Semua sumber: penjadwal.
- Spotify: kodenya ada, tetapi sinyal ranking harus diputuskan ulang bila `popularity` memang tidak tersedia.

**3. Sumber yang terhambat credential atau kebijakan.**
- Spotify: credential (secret salah), lalu keputusan sinyal.
- YouTube: kebijakan (compliance PENDING).
- Apple Music: credential, dan ketentuan Apple (T8) untuk penyimpanan dan penampilan data.

**4. Data yang benar-benar tersedia di database.** Hanya katalog MusicBrainz:
- 2.222 artis, termasuk 628 grup;
- 2.115 keanggotaan;
- 1.706 album;
- 11.951 lagu;
- ID Spotify yang berasal dari URL relation MusicBrainz.

Metrik, chart, penjualan, dan ranking semuanya 0.

**5. Kesiapan fitur.**

| Fitur | Status | Bukti |
| :--- | :--- | :--- |
| Album Comparison | PARTIALLY WORKING. Hanya membandingkan metadata katalog. Semua metrik Spotify `null` | `POST /api/v1/albums/compare` mengembalikan 200. `spotify_popularity` bernilai `null` |
| Top Albums This Month | NOT WORKING | `GET /api/v1/rankings/monthly` mengembalikan `ranking_engine: BLOCKED_PENDING_DECISIONS` dan `youtube_integration: DISABLED_PENDING_COMPLIANCE`. 0 metrik dan 0 run ranking |
| Album Sales Prediction | NOT WORKING (UNAVAILABLE) | `GET /api/v1/models/active` mengembalikan `NOT_CONFIGURED`. `POST /api/v1/predictions/sales` mengembalikan 503 `MODEL_UNAVAILABLE`. `sales_observations` 0 dan Stage 3 training berstatus `NO-GO` |

**6. Satu prioritas berikutnya: memulihkan dan memverifikasi Spotify.**

Alasannya, Spotify adalah satu-satunya sumber metrik yang dibutuhkan Comparison dan Ranking yang tidak terhambat kebijakan. Saat ini Spotify tertahan oleh credential yang salah saja.

Langkahnya:
1. Pemilik proyek mengganti `SPOTIFY_CLIENT_SECRET` di `.env` dengan Client Secret dari Spotify Developer Dashboard. Nilai ini jangan dikirim lewat chat.
2. Jalankan `pytest tests/live -m live -k spotify`. Lalu periksa, tanpa menyimpan apa pun, apakah respons album masih memuat `popularity`.
3. Perbaiki status integrasi agar tidak melaporkan `CONFIGURED` untuk credential yang tidak valid (B5). Ini perubahan kode kecil.
4. Hasil langkah 2 menentukan keputusan `RANKING_SPOTIFY_SIGNAL`. Tanpa sinyal Spotify, ranking tetap tidak bisa berjalan walaupun YouTube disetujui.

Langkah ini RECOMMENDATION dan butuh persetujuan pemilik proyek.

Pekerjaan lain yang berjalan paralel: credential Apple Music dan T8 untuk T4. Keduanya tidak membuka Comparison atau Ranking, karena bobot ranking tidak memasukkan Apple Music.

## 9. Keputusan yang Masih PENDING

| Keputusan | Menghambat |
| :--- | :--- |
| `RANKING_SPOTIFY_SIGNAL`, `RANKING_TIE_METHOD`, `RANKING_MIN_COHORT_SIZE` | Ranking |
| Persetujuan compliance YouTube | Data YouTube dan ranking utama |
| Ketentuan Apple (T8), peran Apple Music dalam ranking | T6, T7 |
| Penyedia penjadwal dan zona waktu snapshot | Semua ingestion berkala |
| Model dan data penjualan berlisensi | Prediction |

Bobot 50% Spotify / 50% YouTube, Percentile Rank, dan Complete Data Default tidak berubah.
