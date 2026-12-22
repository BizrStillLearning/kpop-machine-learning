# Audit Compliance YouTube Data API

Tanggal: 23 Desember 2026. Basis: `main` di `02b54ef`. Audit ini hanya membaca dan tidak mengubah kode. Tidak ada request ke YouTube API. Audit belum diajukan dan integrasi tidak diaktifkan.

## 1. Kesimpulan

**AUDIT NOT VIABLE** untuk ranking utama yang sudah dikonfirmasi: 50% YouTube dan 50% Spotify dalam satu skor gabungan.

Alasannya: kebijakan resmi melarang menggabungkan data YouTube dengan data lain. Larangan ini juga berlaku untuk metrik yang diizinkan lewat amandemen *derived metrics*. Audit tidak membuka jalan untuk skor gabungan lintas platform.

**NEEDS CLARIFICATION** untuk satu alternatif saja: ranking yang hanya memakai data YouTube dan tampil terpisah dengan label jelas. Amandemen *derived metrics* mengizinkan leaderboard dan penyimpanan statistik 36 bulan, tetapi:
- hanya bagi developer yang diaudit dan disetujui;
- hanya untuk "analytics use case", yang tidak didefinisikan;
- contohnya ranking channel, bukan ranking video atau album.

Alternatif ini mengubah metodologi 50/50, jadi butuh keputusan pemilik proyek sebelum dikejar.

Status di kode tidak berubah. Ranking tetap BLOCKED, dan `YOUTUBE_COMPLIANCE_APPROVED` tetap `false`.

## 2. Implementasi Aktual

| Aspek | Kondisi | Bukti |
| :--- | :--- | :--- |
| Data YouTube di DB | Tidak ada: `album_videos` 0 baris, metrik YouTube 0 baris | Query read-only, lihat `INTEGRATION_STATUS_AUDIT.md` |
| Data yang tersimpan dari sumber lain | `artists.youtube_channel_id` berasal dari URL relation MusicBrainz, bukan dari YouTube API | `app/db/models.py:101-103` |
| Pembacaan live | `GET /api/v1/groups/{id}/youtube`: upload terbaru channel tertaut, tanpa skor dan tanpa ranking. Hanya video yang diunggah channel tertaut itu sendiri yang ditampilkan | `app/services/youtube_live.py:51-110` |
| Cache | Di memori proses, `YOUTUBE_CACHE_TTL_SECONDS` default 3600 detik (minimum 60, maksimum 86400). Tidak persisten | `app/core/config.py:64`, `youtube_live.py` |
| Kunci compliance | Client menolak dibuat tanpa `compliance_approved=True`. Endpoint grup mengembalikan `DISABLED_PENDING_COMPLIANCE` | `app/integrations/youtube.py:119-134`, `youtube_live.py:55` |
| Kuota | Batas lokal 2.000 unit per hari per proses, di bawah default Google 10.000 unit | `config.py:62-63` |
| Retensi (untuk data yang nanti disimpan) | Status `VALID` menjadi `STALE` setelah 7 hari. Baris dihapus setelah `expires_at` (paling lama `fetched_at` + 30 hari). Job `youtube_retention` diblokir selama compliance off | `app/ingestion/retention.py`, `app/jobs/runner.py` |
| Snapshot | Job `youtube_snapshot` selalu `BLOCKED`, dan pipeline penyimpanannya belum dibuat | `runner.py` |
| Pemetaan video ke album | Belum ada. Tabel `album_videos` ada, tetapi tidak ada kode yang mengisinya | `grep AlbumVideo(` |
| Pemakaian di ranking | `load_youtube_delta_views` hanya dipanggil bila compliance disetujui. Delta views per periode, bukan view kumulatif | `app/services/ranking.py` |
| API key di repo | Tidak ada. `git grep AIza` tidak menemukan apa pun. Kebijakan melarang menaruh credential di proyek open source | `git grep` |

## 3. Ketentuan Resmi

Semua halaman di bawah dibaca langsung pada 23 Desember 2026 (HTTP 200). Tidak ada halaman yang mencantumkan tanggal "last updated". Perubahan dicatat di halaman *Revision History*, yang tidak dibaca. Kutipan dipotong pendek; tanda "…" menandai potongan.

### 3.1 Penggabungan data lintas platform

| Sumber | Kutipan |
| :--- | :--- |
| Developer Policies Guide, daftar "Don't use YouTube's API to" | "Merge or combine YouTube API data with any other data." |
| Developer Policies Guide, bagian metrik yang diizinkan | "These metrics must not incorporate any other external data sources." |
| Derived metrics policy | "You must distinguish these metrics from metrics sourced from API Data." |

Ranking 50/50 menghitung satu skor dari data YouTube dan Spotify. Ini penggabungan data yang dilarang. Amandemen *derived metrics* tidak memberi pengecualian untuk data eksternal.

### 3.2 Ranking dan metrik turunan

| Sumber | Kutipan |
| :--- | :--- |
| Developer Policies III.E.4.h | API client tidak boleh "access or use API Data to create new or derived data or metrics" |
| Developer Policies Guide, dilarang | "Gamify channel performance by ranking or tracking views between different channels" |
| Developer Policies Guide, diizinkan tanpa amandemen | "Top viewed videos/channels sorted by views, likes/dislikes, subscribers"; "Average daily views in a month" |
| Developer Policies Guide, syarat amandemen | "These policies are only applicable to audited developers with analytics use cases that have explicitly applied for permission" (berlaku "starting June 01, 2026") |
| Derived metrics policy, bagian 5 | "You may rank channel performance or track views between different channels" … contoh: leaderboard "Top YouTuber by View Growth" |
| Derived metrics policy | "Your API Service must reflect an analytics use case on YouTube." |

Tanpa amandemen, yang diizinkan hanya pengurutan memakai angka asli dari API. Percentile rank dan delta views adalah metrik turunan, jadi butuh amandemen.

### 3.3 Penyimpanan snapshot

| Sumber | Kutipan |
| :--- | :--- |
| Developer Policies III.E.4.b | API client "must not store statistics retrieved as Non-Authorized Data for more than 30 days." |
| Developer Policies III.E.4.d | "after 30 calendar days, the API Client must either delete or refresh the stored data." |
| Derived metrics policy, Data Storage | Dengan amandemen: boleh "store metrics (e.g., views, likes, subs count, comment counts) from statistical endpoints for up to 36 calendar months." |

Statistik publik yang diambil dengan API key termasuk Non-Authorized Data. Tanpa amandemen, snapshot bulanan untuk delta views hanya bisa disimpan maksimal 30 hari. Ini cukup untuk menghitung delta antara dua snapshot dalam satu bulan, tetapi tidak cukup untuk riwayat.

### 3.4 Audit dan izin

| Sumber | Kutipan |
| :--- | :--- |
| Quota and Compliance Audits | Kuota di atas default "you must first complete an audit"; default "10,000 units per day" |
| Developer Policies III.D.3 | Kuota tambahan lewat "API Compliance Audit where you must specify the use case" |
| Developer Policies Guide | Bila ragu: "please apply for an API Compliance Audit" |

Tidak ada batas minimum pemakaian untuk mengajukan audit. Halaman-halaman ini tidak mencantumkan kriteria audit. Kewajiban terkait yang ditemukan:
- kebijakan privasi yang dipublikasikan (ToS §7);
- tautan ke YouTube Terms of Service (III.A.1);
- atribusi bahwa YouTube adalah sumber konten (III.F.2.a);
- akses ke versi produk yang sedang berjalan bila diminta (III.H.3).

Proyek ini belum di-deploy, jadi belum ada produk yang bisa diaudit.

## 4. Status

| Pemakaian | Status |
| :--- | :--- |
| Ranking utama 50/50 YouTube dan Spotify | **AUDIT NOT VIABLE**. Penggabungan data dilarang |
| Ranking terpisah yang hanya memakai YouTube | **NEEDS CLARIFICATION**. Butuh audit dan amandemen, serta keputusan pemilik proyek untuk mengubah metodologi |
| Snapshot statistik paling lama 30 hari | Diizinkan tanpa amandemen. Pipeline belum dibuat. Retensi sudah dirancang |
| Tampilan live video channel, tanpa penyimpanan dan tanpa skor | Siap secara teknis. Diaktifkan hanya dengan keputusan tertulis pemilik proyek |

## 5. Keputusan yang Dibutuhkan

1. **Apakah ranking utama tetap 50/50?** Bila ya, ranking tetap BLOCKED tanpa batas waktu, karena audit tidak dapat mengizinkan penggabungan data.
2. **Apakah ranking YouTube terpisah layak dikejar?** Bila ya, prasyarat audit adalah produk yang sudah di-deploy, kebijakan privasi, dan atribusi YouTube. Pengajuan audit adalah tindakan eksternal dan butuh persetujuan pemilik proyek.

## 6. Sumber

- [YouTube API Services Developer Policies](https://developers.google.com/youtube/terms/developer-policies)
- [Developer Policies Guide](https://developers.google.com/youtube/terms/developer-policies-guide)
- [Additional policies for derived metrics and data storage](https://developers.google.com/youtube/terms/derived-metrics-policy)
- [YouTube API Services Terms of Service](https://developers.google.com/youtube/terms/api-services-terms-of-service)
- [Quota and Compliance Audits](https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits)
