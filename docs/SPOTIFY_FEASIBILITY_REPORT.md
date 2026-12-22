# Laporan Kelayakan Integrasi Spotify

Tanggal: 23 Desember 2026. Basis: `main` di `757b620`. Laporan ini lanjutan dari [`INTEGRATION_STATUS_AUDIT.md`](INTEGRATION_STATUS_AUDIT.md).

Audit ini hanya membaca:
- Kode, konfigurasi, dan database tidak diubah.
- Tidak ada request ke Spotify API dan tidak ada ingestion.
- Credential tidak ditampilkan.

## 1. Kesimpulan

**Spotify tidak lagi layak menjadi sumber metrik ranking.** Menurut dokumentasi resmi, Web API sudah tidak mengembalikan satu pun metrik engagement:

- `popularity` dihapus dari album, artis, dan track.
- `followers` dihapus dari artis.

Web API juga tidak pernah menyediakan jumlah stream.

Spotify tetap berguna sebagai **sumber metadata dan penautan**: ID Spotify, UPC (`external_ids`, sudah dipulihkan Maret 2026), daftar track, dan gambar cover.

Memperbaiki credential hanya akan membuat autentikasi berhasil. Langkah itu tidak menghasilkan metrik.

**Akibatnya, ranking 50% Spotify / 50% YouTube tidak bisa dihitung, walaupun YouTube nanti disetujui.** Bobot itu keputusan produk dan tidak saya ubah. Keputusan baru dibutuhkan dari pemilik proyek (lihat §7).

## 2. Kondisi Implementasi Aktual

| Aspek | Kondisi | Bukti |
| :--- | :--- | :--- |
| Autentikasi | Client Credentials Flow (`grant_type=client_credentials`) ke `https://accounts.spotify.com/api/token`. Tidak memakai OAuth pengguna, jadi tidak ada scope. Token di-cache dan diperbarui sebelum kedaluwarsa | `app/integrations/spotify.py:71-82`, `app/core/config.py:44` |
| Guard credential | Menolak bila ID atau secret kosong, atau bila secret sama dengan ID | `spotify.py:44-51` |
| Endpoint yang dipakai | `GET /albums/{id}`, `GET /artists/{id}`, `GET /artists/{id}/albums?include_groups=album,single`, dan `next` dari paging track album | `spotify.py:156-185` |
| Endpoint yang tidak dipakai | Search, Get Several, Top Tracks, New Releases | `grep` pada `app/integrations` dan `app/ingestion` |
| Data yang diminta | Album: `id`, `name`, `album_type`, `release_date`, `total_tracks`, `images`, `artists`, `external_ids.upc`, `tracks`, `popularity` (opsional). Artis: `id`, `name`, `images`, `genres`, `popularity`, `followers` (semuanya opsional) | `app/schemas/external/spotify.py` |
| Penautan katalog (`spotify_catalog_sync`) | Album ditautkan hanya bila `external_ids.upc` sama dengan barcode MusicBrainz untuk artis yang sama. `popularity` dan `followers` tidak dibaca | `app/ingestion/spotify_catalog.py:6,133` |
| Snapshot (`spotify_snapshot`) | Menyimpan `spotify_popularity` dan `spotify_artist_followers` ke `external_platform_metrics`. Bila `popularity` kosong, nilainya `NULL` dan baris ditandai `UNAVAILABLE`. Tidak pernah diisi 0 | `app/ingestion/spotify_pipeline.py:109-120` |
| Schema | `artists.spotify_artist_id`, `albums.spotify_album_id`, dan `songs.spotify_track_id` (unik). `external_platform_metrics.spotify_popularity` (0–100) dan `spotify_artist_followers`. `monthly_rankings.spotify_percentile` | `app/db/models.py:87,197,239,380-426,532` |
| Data di DB | 554 artis dan 741 album punya ID Spotify. Semuanya dari URL relation MusicBrainz. Tidak ada run Spotify, dan 0 baris metrik | Query read-only, lihat audit 23 Des |
| Test | Test unit adapter (token, retry, paging, guard). Test integration pipeline dan penautan katalog, semuanya memakai respons tiruan. 1 live test | `tests/unit/test_adapters.py`, `tests/unit/test_catalog_integrations.py`, `tests/unit/test_apple_music.py:255`, `tests/integration/test_ingestion.py`, `tests/integration/test_catalog.py`, `tests/integration/test_album_catalog.py`, `tests/live/test_live_apis.py` |

**Pemakaian metrik Spotify di fitur:**
- **Comparison:** `services/catalog.py:53-57,173`. Mengambil `spotify_popularity` terbaru per album dan menampilkannya sebagai indikator 0–100.
- **Daftar album:** opsi `sort_by=spotify_popularity` (`api/v1/albums.py:29`).
- **Monthly ranking:** `services/ranking.py:95-118` `load_spotify_signals`. Hanya membaca baris `VALID` dengan `spotify_popularity` tidak `NULL`, memakai metode `latest` atau `period_average`. Satu-satunya sinyal Spotify di ranking adalah `popularity`.

## 3. Penyebab `invalid_client`

**CONFIRMED: nilai `SPOTIFY_CLIENT_SECRET` di `.env` sama persis dengan `SPOTIFY_CLIENT_ID`.** Keduanya terisi dan sama panjangnya (32 karakter). Yang diperiksa hanya kesamaan dan panjang, isinya tidak ditampilkan.

Kronologinya:
- 15 Des: Spotify mengembalikan `400 invalid_client`.
- Sejak itu: guard di `spotify.py:46` menolak konfigurasi ini sebelum ada request. Live test 22 Des gagal dengan `ConfigurationError: SPOTIFY_CLIENT_SECRET equals SPOTIFY_CLIENT_ID`.

Dokumentasi resmi Client Credentials Flow menyebut: "invalid_client means the Client ID or Client Secret is wrong."

**NOT VERIFIED:** apakah aplikasi Spotify proyek ini masih aktif dan memenuhi syarat Development Mode. Syarat terbaru mewajibkan pemilik app punya akun Premium (blog 6 Feb 2026). Hal ini baru bisa dibuktikan setelah secret diperbaiki.

## 4. Kemampuan API Terkini

Sumber: dokumentasi resmi Spotify for Developers, dibaca 23 Desember 2026.

**Field yang dihapus (changelog Februari 2026):**
- Album: `album_group`, `available_markets`, `external_ids`, `label`, `popularity`.
- Artis: `followers`, `popularity`.
- Track: `available_markets`, `external_ids`, `linked_from`, `popularity`.

Changelog menyebut perubahan field berlaku "for their occurances in all responses".

**Pemulihan (changelog Maret 2026):** "The external_ids field is restored on albums and tracks after its removal in February 2026." `popularity`, `followers`, `label`, dan `available_markets` **tidak** dipulihkan.

**Referensi Get Album dan Get Artist saat ini:**
- Get Album: tidak lagi mencantumkan `popularity`. `external_ids` (isrc, ean, upc) dan `label` ditandai *Deprecated*.
- Get Artist: hanya mencantumkan `external_urls`, `href`, `id`, `images`, `name`, `type`, dan `uri`. Tidak ada `popularity`, `followers`, atau `genres`.

**Endpoint yang dihapus:** Get Several Albums, Get Several Artists, Get Several Tracks, Get Artist's Top Tracks, Get New Releases, Get Available Markets, dan beberapa endpoint pengguna, library, dan playlist. Batas Search turun dari 50 menjadi 10.

**Endpoint yang masih tersedia:** `GET /albums/{id}`, `GET /artists/{id}`, `GET /artists/{id}/albums`, Get Album Tracks, dan Get Track. Semua endpoint yang dipakai aplikasi termasuk di sini.

**Autentikasi:** Client Credentials memberi akses server-to-server ke metadata album, artis, dan track tanpa data pengguna. Tidak ada scope dan tidak ada refresh token. Token berlaku 3600 detik.

**Mode akses:**
- **Development Mode** (blog 6 Feb 2026): pemilik app wajib punya Premium, maksimal 5 pengguna terotorisasi, dan akses endpoint dibatasi. Berlaku 11 Feb untuk app baru dan 9 Mar untuk app lama.
- **Kuota** (blog 23 Jul 2026): maksimal 25 app per akun developer, dan kuota dihitung per akun developer. Respons 429 karena kuota memuat `"reason": "QUOTA_EXCEEDED"`.
- **Extended Quota:** kriterianya tidak tercantum di halaman yang dibaca. Sumber pihak ketiga menyebut syaratnya badan usaha terdaftar dan sekitar 250.000 pengguna aktif bulanan. Ini **NOT VERIFIED** dari sumber resmi.
- **Apakah penghapusan field hanya berlaku untuk Development Mode:** dokumentasi resmi tidak menyatakannya. Changelog menulis "all responses" (NOT VERIFIED). Proyek ini tidak memenuhi syarat Extended Quota, jadi perbedaan ini tidak mengubah kesimpulan.

### 4.1 Pembaruan Desember 2026

Sumber: dokumentasi resmi, dibaca 23 Desember 2026.

**Changelog Desember 2026:**
- Development Mode berganti nama menjadi *Personal tier*, dan Extended Quota menjadi *Business tier*.
- Get Several Albums, Get Several Artists, dan Get Several Tracks dipulihkan (`[REVERTED]`).
- `label` dan `available_markets` pada album juga dipulihkan.
- **`popularity` dan `followers` tidak dipulihkan.** Changelog Mei, Juli, dan Desember 2026 tidak menyebut kedua field itu.

**Business tier** (changelog dan blog 8 Des 2026):
- "Applicants need a registered business, Know Your Business (KYB) verification, and approval for their integration."
- "The requirement for 250,000 monthly active users has been removed."
- Personal tier untuk "hobby projects, learning, and personal, non-commercial use", dengan maksimal 5 pengguna.
- Ketentuan baru berlaku untuk developer lama mulai 7 Januari 2027.

**Spotify Developer Terms** (versi 8 Des 2026), kutipan langsung:
- IV.2.1.1 melarang "using the Spotify Platform or any Spotify Content to train, fine-tune, or otherwise improve a machine learning or AI model."
- IV.3.1.1: "you may not create persistent copies of, store, aggregate or create compilations or databases of Spotify Content" dan "You may not store Spotify Content indefinitely."

Dampaknya ke proyek ini:
- Data Spotify **tidak boleh** dipakai untuk melatih model Sales Prediction.
- Desain `spotify_snapshot` dan penyimpanan metadata Spotify di DB perlu ditinjau terhadap IV.3.1.1. Penyimpanan ID Spotify yang berasal dari URL relation MusicBrainz juga perlu dinilai: apakah termasuk "Spotify Content". Statusnya **Pending Decision**, butuh peninjauan pemilik proyek.

**Status aplikasi Spotify proyek: NOT VERIFIED.** Status aplikasi hanya bisa dilihat di Developer Dashboard atau lewat autentikasi yang berhasil, dan secret di `.env` masih salah.

## 5. Klasifikasi Kelayakan

Keberhasilan autentikasi tidak sama dengan tersedianya metrik.

| Kemampuan | Klasifikasi | Keterangan |
| :--- | :--- | :--- |
| Autentikasi Client Credentials | NOT VERIFIED | Gagal karena secret salah, dan itu masalah konfigurasi. Setelah diperbaiki masih perlu dibuktikan, termasuk syarat Premium |
| Metadata album dan artis (`GET /albums/{id}`, `/artists/{id}`, `/artists/{id}/albums`) | AVAILABLE | Masih terdokumentasi. Belum pernah dipanggil sukses dengan credential proyek |
| UPC album (`external_ids.upc`) untuk penautan | RESTRICTED | Dipulihkan Maret 2026, tetapi berlabel *Deprecated* di referensi dan bisa hilang lagi |
| Daftar track album | AVAILABLE | Get Album Tracks masih terdokumentasi |
| `label`, `available_markets` album | AVAILABLE | Dihapus Feb 2026, dipulihkan Des 2026 (§4.1) |
| `popularity` album dan track | UNAVAILABLE | Dihapus Feb 2026, tidak dipulihkan |
| `popularity` dan `followers` artis | UNAVAILABLE | Dihapus Feb 2026, tidak dipulihkan |
| `genres` artis | UNAVAILABLE | Tidak lagi tercantum di Get Artist |
| Jumlah stream atau pendengar | UNAVAILABLE | Tidak pernah disediakan Web API |
| Artist Top Tracks, New Releases | UNAVAILABLE | Dihapus Feb 2026. Tidak dipakai aplikasi |
| Endpoint batch (Get Several) | AVAILABLE | Dipulihkan Des 2026. Tidak dipakai aplikasi |
| Search | RESTRICTED | Maksimal 10 hasil. Tidak dipakai aplikasi |
| Business tier (dulu Extended Quota) | RESTRICTED | Butuh badan usaha terdaftar, verifikasi KYB, dan persetujuan integrasi. Syarat 250.000 MAU dihapus. Tetap tidak memulihkan `popularity` |
| Pemakaian data Spotify untuk melatih model ML | UNAVAILABLE | Dilarang Developer Terms IV.2.1.1 |

## 6. Dampak ke Fitur

| Fitur | Dampak |
| :--- | :--- |
| Album Comparison | Kolom Spotify akan selalu `null` ("tidak tersedia"). Comparison tetap berfungsi dengan metadata katalog. Data hilang tidak diisi 0, jadi tampilannya tetap jujur |
| Daftar album, `sort_by=spotify_popularity` | Pengurutan ini tidak berarti lagi karena semua nilainya `null` |
| Spotify snapshot | Kalau dijalankan, hasilnya hanya baris `UNAVAILABLE`: ada request dan baris, tapi tanpa nilai. Job ini sebaiknya tidak diaktifkan sampai ada keputusan |
| Monthly ranking | `load_spotify_signals` tidak akan menemukan baris `VALID`. Tidak ada album dengan sinyal Spotify, jadi ranking utama (Complete Data Default) **tidak mungkin terisi** dengan bobot 50/50. Ranking parsial pun hanya bisa memakai YouTube, yang masih terkunci compliance. `RANKING_SPOTIFY_SIGNAL` (`latest` atau `period_average`) hanya memilih cara merangkum `popularity`, jadi kedua pilihan tidak ada artinya lagi |
| Penautan katalog (`spotify_catalog_sync`) | Masih layak, karena memakai UPC dan endpoint yang tersedia |

## 7. Rekomendasi

Dari tiga pilihan di tugas:

1. **Dipulihkan dengan implementasi saat ini:** tidak layak untuk metrik. Layak hanya untuk metadata dan penautan.
2. **Perubahan arsitektur atau strategi pengambilan data:** tidak ada jalur resmi Web API yang menyediakan metrik pengganti. Memakai sumber tidak resmi (scraping, API pihak ketiga) melanggar aturan proyek di `AGENTS.md` §2.3 dan tidak direkomendasikan.
3. **Tidak lagi layak menjadi sumber metrik utama: ini kesimpulan laporan.**

**Satu langkah berikutnya (RECOMMENDATION): pemilik proyek memutuskan ulang komposisi ranking.** Saat ini bobot 50/50 tidak bisa dihitung, karena salah satu dari dua sumbernya tidak punya metrik. Keputusan ini harus diambil sebelum ada pekerjaan kode lain pada ranking atau Spotify.

Hal-hal yang perlu diputuskan:
- Sumber engagement apa yang menggantikan porsi Spotify. Kandidat yang sudah ada di repository adalah posisi chart Apple Music, tetapi itu urutan popularitas, bukan jumlah stream, dan statusnya masih BLOCKED karena credential dan T8.
- Apakah ranking untuk sementara hanya memakai satu sumber.
- Apakah Top Albums This Month ditunda.

Langkah pendukung, setelah keputusan itu:
- Pemilik proyek mengganti `SPOTIFY_CLIENT_SECRET` di `.env`. Nilainya jangan dikirim lewat chat.
- Jalankan `pytest tests/live -m live -k spotify` untuk membuktikan autentikasi dan metadata. Ini **bukan** bukti metrik tersedia.
- Lalu putuskan apakah `spotify_catalog_sync` dijalankan untuk penautan UPC dan daftar track.

Jangan membuat skor pengganti dari field yang tersisa (misalnya jumlah track atau tanggal rilis). Itu bukan metrik engagement.

## 8. Sumber

Halaman resmi Spotify for Developers, dibaca 23 Desember 2026:
- [Web API changes, February 2026](https://developer.spotify.com/documentation/web-api/references/changes/february-2026)
- [Web API changes, March 2026](https://developer.spotify.com/documentation/web-api/references/changes/march-2026)
- [Update on developer access and platform security (6 Feb 2026)](https://developer.spotify.com/blog/2026-02-06-update-on-developer-access-and-platform-security)
- [Web API quota updates for Development Mode (23 Jul 2026)](https://developer.spotify.com/blog/2026-07-23-web-api-quota-updates)
- [Get Album](https://developer.spotify.com/documentation/web-api/reference/get-an-album)
- [Get Artist](https://developer.spotify.com/documentation/web-api/reference/get-an-artist)
- [Client Credentials Flow](https://developer.spotify.com/documentation/web-api/tutorials/client-credentials-flow)
- [Quotas and rate limits](https://developer.spotify.com/documentation/web-api/concepts/quota-modes)
- [Web API changes, December 2026](https://developer.spotify.com/documentation/web-api/references/changes/december-2026)
- [Web API changes, July 2026](https://developer.spotify.com/documentation/web-api/references/changes/july-2026)
- [Web API changes, May 2026](https://developer.spotify.com/documentation/web-api/references/changes/may-2026)
- [Updates to Spotify for Developers (8 Des 2026)](https://developer.spotify.com/blog/2026-12-08-updates-to-spotify-for-developers)
- [Updating the criteria for Web API extended access (15 Apr 2025)](https://developer.spotify.com/blog/2025-04-15-updating-the-criteria-for-web-api-extended-access)
- [Spotify Developer Terms](https://developer.spotify.com/terms)

Sumber pihak ketiga, hanya sebagai konteks dan bukan dasar kesimpulan: [rspotify issue #550](https://github.com/ramsayleung/rspotify/issues/550), [TechCrunch, 6 Feb 2026](https://techcrunch.com/2026/02/06/spotify-changes-developer-mode-api-to-require-premium-accounts-limits-test-users/), [Sonovault](https://sonovault.now/compare/spotify-api).
