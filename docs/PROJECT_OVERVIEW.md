# Project Overview — K-pop Machine Learning

## 1. Ringkasan Eksekutif

**K-pop Machine Learning** adalah proyek *greenfield* untuk membangun platform analitik performa album K-pop yang transparan dan berbasis sumber data terverifikasi, sekaligus menjadi wadah riset machine learning untuk prediksi penjualan album. Dengan target skala awal ~100 pengguna, proyek ini memprioritaskan **kualitas rekayasa perangkat lunak, keandalan data, kepatuhan kebijakan platform, dan integritas metodologis**.

---

## 2. Strategi Pengembangan: Staged Development (`CONFIRMED`)

1. **Stage 1 — Data Foundation (`CONFIRMED`):** Membangun fondasi integrasi, *ingestion*, validasi, normalisasi, dan penyimpanan data dari MusicBrainz API, Spotify Web API, dan YouTube Data API v3.
2. **Stage 2 — Core Application (`CONFIRMED`):** Mengembangkan dua fitur aktif: **Album Comparison** dan **Top Albums This Month**.
3. **Stage 3 — ML Research (`CONFIRMED` / `DEFERRED`):** Melanjutkan penelitian dataset legal, EDA, penilaian kualitas data, baseline model, eksperimen, dan evaluasi secara terpisah.
4. **Stage 4 — ML Integration (`CONFIRMED`):** Mengintegrasikan model ke aplikasi; prediksi hanya dilayani setelah dataset dan evaluasi memenuhi kriteria kelayakan (Des 2026: jalur integrasi selesai, belum ada model).

---

## 3. Ruang Lingkup Fitur (`CONFIRMED`)

### Active Development (Stage 2)
1. **Album Comparison (`CONFIRMED`):** Membandingkan 2–4 album melalui `POST /api/v1/albums/compare` menggunakan metadata dan metrik platform yang tersedia, lengkap dengan atribusi sumber, waktu pembaruan, dan *disclaimer* metrik.
2. **Top Albums This Month (`CONFIRMED`):** **Engagement-Based Digital Popularity / Engagement Ranking** (bukan *physical sales ranking*) dengan bobot **50% Spotify / 50% YouTube**, normalisasi *Percentile Rank*, dan kebijakan **Complete Data Default** (Main Ranking vs Partial Ranking berlabel `PARTIAL SCORE`).

### Deferred Features (Stage 3–4 — `DEFERRED`)
3. **Album Sales Prediction — 7 Days (`DEFERRED`):** Tetap menjadi tujuan jangka panjang; dilarang diimplementasikan pada Stage 1–2.
4. **Album Sales Prediction — 30 Days (`DEFERRED`):** Tetap menjadi tujuan jangka panjang; penjualan bulan kalender tidak boleh dianggap sebagai penjualan 30 hari pertama pascarilis.

### Di Luar Ruang Lingkup (`NOT APPLICABLE`)
- Autentikasi pengguna kompleks, sistem pembayaran, atau platform komersial skala besar.
- Kurasi manual wajib atas data penjualan fisik pada Stage 2.
- *Web scraping* otomatis tanpa izin terhadap situs tertutup (Hanteo/Circle/fan-aggregators).

---

## 4. Ringkasan Status Keputusan

| Topik | Posisi / Keputusan | Status |
| :--- | :--- | :--- |
| Strategi Pengembangan | Staged Development (Stage 1 → 4) | `CONFIRMED` |
| Fitur Aktif (Stage 2) | Album Comparison & Top Albums This Month | `CONFIRMED` |
| Prediksi Penjualan 7 Hari & 30 Hari | Terintegrasi di Stage 4; `UNAVAILABLE` sampai ada model yang lolos *promotion gate* | `CONFIRMED` (integrasi) / model `PENDING` dataset |
| Ranking Weights | 50% Spotify, 50% YouTube (*Digital Popularity / Engagement Ranking*) | `CONFIRMED` |
| Ranking Normalization | *Percentile Rank* (detail *ties* & *min cohort size* masih `PENDING`) | `CONFIRMED` / `PENDING` |
| Missing-Data Policy | *Complete Data Default* (Main Ranking) + Partial Ranking (`PARTIAL SCORE`, tanpa nilai `0`) | `CONFIRMED` |
| Physical Sales Policy | Tidak dipakai di Stage 2; tetap potensi riset Stage 3 | `CONFIRMED` |
| Ranking Definition | *Engagement-Based Ranking* (seluruh katalog aktif; YouTube pakai $\Delta$ views antar-snapshot) | `CONFIRMED` |
| Database Additions | Penambahan entitas `album_videos` dan `ranking_runs` | `CONFIRMED` |
| Album Comparison API | `POST /api/v1/albums/compare` (JSON body, 2–4 album, unik, UUID) | `CONFIRMED` |
| Hosting & Scheduler | Arsitektur PaaS terpisah & Scheduled Cron jobs (provider konkret `PENDING`) | `CONFIRMED` / `PENDING` |
| Repository License | **MIT License** (*source code* proyek saja; tidak mencakup data/API pihak ketiga) | `CONFIRMED` |
| Technology Stack | Next.js + TypeScript, Python + FastAPI, PostgreSQL, Pandas/NumPy, Scikit-learn, Joblib | `RECOMMENDED` |

---

## 5. Risiko Utama & Mitigasi

1. **Kepatuhan Retensi Data YouTube API (Tinggi):** YouTube API Services Developer Policies melarang penyimpanan statistik *Non-Authorized Data* lebih dari 30 hari kalender tanpa *refresh* atau penghapusan. *Mitigasi:* Desain retensi ephemeral ≤ 30 hari untuk data mentah YouTube (`VALID`/`STALE`/`EXPIRED`/`UNAVAILABLE`) sambil memverifikasi kepatuhan penuh penyimpanan skor turunan sebelum implementasi (`PENDING`).
2. **Keterbatasan Metrik Spotify (Sedang):** Spotify `popularity` (0–100) bukan jumlah stream aktual, tidak punya histori resmi, dan endpoint `audio-features` diblokir di *Development Mode*. *Mitigasi:* Membangun snapshot harian mandiri dan menampilkan *disclaimer* eksplisit di UI/API.
3. **Risiko Scope Creep ke ML Prematur (Sedang):** *Mitigasi:* Pemisahan tegas Stage 1–2 vs Stage 3–4 (`DEFERRED`).

---

## 6. Status Implementasi (Desember 2026)

| Tahap | Status | Ringkasan |
| :--- | :--- | :--- |
| Stage 1 — Data Foundation | **Selesai** (dengan YouTube `DISABLED`) | 9 entitas + migrasi, adapter MusicBrainz & Spotify (diuji *mock*), pipeline Extract→Validate→Normalize→Resolve→Persist, `ingestion_runs`, scheduler CLI dengan *advisory lock*. |
| Stage 2 — Core Application | **Selesai secara fungsional, data ranking terbatas** | Album Comparison end-to-end; halaman & API Top Albums This Month. Ranking terblokir oleh keputusan `PENDING` dan ketiadaan data YouTube. |
| Stage 3 — ML Research | **Berjalan; training `NO-GO`** | Audit ulang dataset (Circle Chart melarang TDM/ML tanpa izin; Hanteo tanpa data publik berlisensi). Pipeline riset `ml/` (gerbang lisensi, fitur anti-leakage, split temporal + embargo, baseline & kandidat, evaluasi, artefak) selesai & diuji; tidak ada model terlatih. |
| Stage 4 — ML Integration | **Integrasi selesai; prediksi `UNAVAILABLE`** | `GET /models/active`, `POST /predictions/sales`, halaman `/predictions`, loader artefak dengan validasi gate/checksum/versi/skema. Tidak ada model yang dapat dilayani (Phase 3 tanpa artefak). |

### 6.1 Risiko Baru
4. **Penghapusan field Spotify (Tinggi):** Spotify Web API Changelog Februari 2026 (`https://developer.spotify.com/documentation/web-api/references/changes/february-2026`) mencantumkan `popularity` (album) serta `followers` dan `popularity` (artist) sebagai **[REMOVED]**; per Desember 2026 belum ada *revert* untuk field tersebut (hanya `external_ids` yang di-*revert* pada Maret 2026). *Mitigasi:* nilai disimpan `NULL`/`UNAVAILABLE`; keputusan sinyal pengganti atau pengajuan akses tingkat bisnis (*Business Tier*) masih `PENDING`.
5. **Ketiadaan dataset penjualan berlisensi (Tinggi, Stage 3):** Riset ML tidak dapat menghasilkan model. *Mitigasi:* pipeline siap pakai dengan gerbang lisensi; keputusan lisensi kemitraan Hanteo/KMCA `PENDING` pemilik proyek (DATA_DOCUMENTATION §7.2).
