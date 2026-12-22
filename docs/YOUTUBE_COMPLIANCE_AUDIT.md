# Audit Compliance YouTube Data API

Tanggal: 23 Desember 2026. Basis: `main` di `eac05fa`. Audit ini hanya membaca dan tidak mengubah kode. Tidak ada request ke YouTube API.

## 1. Kesimpulan

**Penyimpanan data YouTube saat ini patuh, karena tidak ada data yang disimpan.** Statistik hanya dibaca live dan di-cache di memori paling lama 1 jam.

**Pemakaian YouTube untuk ranking belum dapat dibuktikan patuh, dan kemungkinan tidak diizinkan tanpa audit.** Menurut panduan kebijakan resmi:
- *derived metrics* hanya boleh dibuat oleh developer yang sudah lolos audit, berlaku sejak 1 Juni 2026;
- menggabungkan data YouTube dengan data sumber lain dilarang;
- meranking channel dilarang.

Ranking utama 50% Spotify / 50% YouTube memakai kedua hal tersebut. Karena itu ranking tetap **BLOCKED** dan `YOUTUBE_COMPLIANCE_APPROVED` tetap `false`.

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
| Pemakaian di Comparison | Blok `youtube_metrics` berisi `null` dan `UNAVAILABLE` selama compliance off | `app/services/catalog.py` `_youtube_block` |

## 3. Ketentuan Resmi

Sumber: halaman resmi Google, dibaca 23 Desember 2026. Sebagian isi Developer Policies dibaca dari ringkasan otomatis, bukan teks lengkap. Bagian itu ditandai **NOT VERIFIED verbatim** dan perlu dibaca langsung oleh pemilik proyek.

| Ketentuan | Isi | Dampak |
| :--- | :--- | :--- |
| Penyimpanan API Data (Developer Policies III.E.4) | Data boleh disimpan paling lama 30 hari, lalu harus di-refresh atau dihapus. NOT VERIFIED verbatim | Desain retensi 30 hari di `retention.py` sudah sejalan. Pipeline penyimpanannya belum ada |
| Derived metrics (Developer Policies Guide) | Membuat metrik turunan hanya diizinkan untuk developer yang sudah diaudit, sejak 1 Juni 2026 | Percentile YouTube dan skor gabungan termasuk metrik turunan. Butuh audit |
| Penggabungan data (Developer Policies Guide) | Menggabungkan data YouTube dengan data lain dan meranking atau menilai channel dilarang | Ranking gabungan Spotify dan YouTube kemungkinan tidak diizinkan dalam bentuk apa pun tanpa izin tertulis |
| Audit kuota (Quota and Compliance Audits) | Audit wajib sebelum kuota di atas 10.000 unit per hari | Pemakaian saat ini di bawah batas itu. Audit tetap dibutuhkan untuk derived metrics |
| API Services Terms §6 | YouTube berhak memantau dan mengaudit pemakaian | Implementasi harus bisa menunjukkan retensi dan penghapusan |

## 4. Status

| Pemakaian | Status |
| :--- | :--- |
| Tampilan live video channel, tanpa penyimpanan dan tanpa skor | Siap secara teknis. Diaktifkan hanya dengan keputusan tertulis pemilik proyek |
| Penyimpanan snapshot statistik | **Blocked**: belum ada pipeline. Retensinya sudah dirancang |
| Ranking dan percentile YouTube | **Blocked**: butuh audit compliance YouTube dan izin untuk *derived metrics* dan penggabungan data |

## 5. Tindakan yang Dibutuhkan

1. **Pemilik proyek** membaca langsung Developer Policies III.E.4 dan Developer Policies Guide (bagian *derived metrics*).
2. **Pemilik proyek** mengajukan audit compliance YouTube API Services bila tetap ingin memakai YouTube untuk ranking. Prosesnya ada di halaman *Quota and Compliance Audits*.
3. Setelah ada hasil audit tertulis, tentukan apakah ranking gabungan diizinkan. Bila tidak diizinkan, bobot 50/50 tidak dapat dipakai, dan perubahan bobot butuh keputusan pemilik proyek.

Kode tidak diubah. `YOUTUBE_COMPLIANCE_APPROVED` tetap `false`.

## 6. Sumber

- [YouTube API Services Developer Policies](https://developers.google.com/youtube/terms/developer-policies)
- [Developer Policies Guide](https://developers.google.com/youtube/terms/developer-policies-guide)
- [YouTube API Services Terms of Service](https://developers.google.com/youtube/terms/api-services-terms-of-service)
- [Quota and Compliance Audits](https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits)
