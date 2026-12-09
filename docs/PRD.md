# Product Requirements Document (PRD) — K-pop Machine Learning

Dokumen ini merinci kebutuhan fungsional, non-fungsional, dan kriteria penerimaan untuk fitur aktif (**Stage 2**) serta spesifikasi fitur yang ditunda (**Stage 3–4 — `DEFERRED`**).

---

## 1. Fitur Aktif 1: Album Comparison (`CONFIRMED` — Stage 2)

### 1.1 Deskripsi
Memungkinkan pengguna membandingkan **2 hingga 4 album** secara berdampingan melalui `POST /api/v1/albums/compare` menggunakan metadata dan metrik yang benar-benar tersedia dan dapat diverifikasi. Frontend dapat menggunakan *query parameter* URL agar halaman perbandingan dapat dibagikan (*shareable*), lalu mengirimkan daftar ID ke backend via `POST`.

### 1.2 Dimensi Perbandingan
| Dimensi | Sumber & Aturan Penyajian | Status |
| :--- | :--- | :--- |
| Judul, Cover, Tipe Rilis, Track Count | MusicBrainz API / Spotify Web API | `CONFIRMED` |
| Nama Artis | Entitas `artists` terstandarisasi | `CONFIRMED` |
| Tanggal Perilisan | ISO-8601 (`YYYY-MM-DD`) | `CONFIRMED` |
| Metrik Spotify | `popularity` (0–100) & *artist followers*; **wajib disertai keterangan bukan jumlah stream aktual** | `CONFIRMED` |
| Metrik YouTube | `viewCount`, `likeCount`, `commentCount` dari video resmi terkurasi (`album_videos`); **wajib disertai keterangan bukan penjualan fisik** | `CONFIRMED` |
| Penjualan Album Fisik | **Tidak digunakan pada Stage 2** (`CONFIRMED` — tidak ada kewajiban kurasi manual di Stage 2) | `NOT APPLICABLE` (Stage 2) |

### 1.3 Kebutuhan Fungsional & UX States
- **FR-1.1 (Validasi Input):** Minimal 2 album, maksimal 4 album, tanpa ID duplikat, seluruh ID berformat UUID valid, dan penanganan konsisten jika ada album yang tidak ditemukan.
- **FR-1.2 (Data Hilang Jujur):** Jika metrik tidak tersedia (`UNAVAILABLE` / `EXPIRED`), tampilkan **"Data Tidak Tersedia"** (`null` di API), **bukan** angka `0`.
- **FR-1.3 (Atribusi & Timestamp):** Setiap metrik wajib menampilkan nama sumber, status ketersediaan/kesegaran, dan `last_updated_at`.
- **FR-1.4 (UI States):** Halaman wajib menangani *loading state* (skeleton), *empty state*, dan *error state*.

---

## 2. Fitur Aktif 2: Top Albums This Month (`CONFIRMED` — Stage 2)

### 2.1 Identitas & Definisi Ranking (`CONFIRMED`)
- **Identitas Resmi:** **Digital Popularity / Engagement Ranking** (wajib diberi label eksplisit bahwa ini **bukan** *physical sales ranking*).
- **Definisi (*Engagement-Based Ranking*):** Mencakup **seluruh album dalam katalog yang dipantau**, tidak terbatas pada album yang dirilis pada bulan berjalan. Album lama dapat masuk ranking apabila memperoleh *engagement* pada periode tersebut.
- **Bobot Resmi:** **50% Spotify** + **50% YouTube**.
- **Metrik YouTube Bulanan:** Wajib menggunakan **perubahan views antar-snapshot ($\Delta$ views)** dalam periode ranking, **bukan** *cumulative views*.
- **Normalisasi:** **Percentile Rank** (nilai lebih tinggi menghasilkan skor lebih tinggi; detail *tie-handling* dan *minimum cohort size* masih `PENDING`).

### 2.2 Kebijakan Missing Data: Complete Data Default (`CONFIRMED`)
- **Main Ranking:** Hanya menampilkan album yang memiliki data Spotify **dan** YouTube yang lengkap dan valid.
- **Partial Ranking:** Album yang hanya memiliki satu sumber dapat ditampilkan pada daftar/tab terpisah dengan label **`PARTIAL SCORE`** yang jelas.
- **Aturan Ketat:**
  - *Missing value* **dilarang** diisi dengan angka `0`.
  - Redistribusi bobot proporsional (100% dari satu sumber tersedia) **hanya** digunakan pada perhitungan *Partial Score*.
  - *Main Ranking* dan *Partial Ranking* **tidak boleh dicampur** tanpa pemisahan dan penjelasan eksplisit di UI/API.

- **FR-2.3 Pemisahan Status Ranking & Transparansi (`CONFIRMED`):**
  - **Month-to-Date (`mtd`):** Ranking sementara untuk bulan berjalan, diperbarui secara berkala.
  - **Finalized (`finalized`):** Ranking bulanan yang dikunci setelah akhir periode dan seluruh perhitungan selesai.
  - Halaman wajib menampilkan metodologi, bobot (50/50), metode normalisasi (*Percentile Rank*), kebijakan *Complete Data Default*, sumber data, dan `calculated_at` / `last_updated_at`.

### 2.4 Spesifikasi Normalisasi: Percentile Rank (`CONFIRMED` Metode, `PENDING` Detail Algoritma)
- **Arah Peringkat (`CONFIRMED`):** Nilai metrik lebih tinggi menghasilkan skor persentil lebih tinggi (rentang `0–100`).
- **Metode Dasar (`RECOMMENDED`):** $\text{Percentile}(x) = \frac{\text{rank}(x)}{N} \times 100$ pada kohort album yang dievaluasi dalam periode tersebut.
- **Penanganan Nilai Sama (*Ties*) (`PENDING`):** Direkomendasikan metode *average rank* (nilai sama mendapat rata-rata peringkat yang sama) agar adil bagi skor identik.
- **Penanganan Sampel Kecil (*Minimum Cohort Size*) (`PENDING`):** Jika jumlah album aktif $N$ terlalu kecil (misal $N < 10$), resolusi persentil menjadi kasar; direkomendasikan menampilkan peringatan ukuran kohort atau menetapkan batas minimum $N$ sebelum ranking dipublikasikan.
- **Keterbatasan (`CONFIRMED`):** *Percentile Rank* menghilangkan informasi jarak absolut antarperingkat (misal selisih 10 juta vs 1 juta views tidak tercermin dalam jarak skor persentil).

---

## 3. Album Sales Prediction (Stage 3 & 4)

> **Status (Des 2026):** Integrasi Stage 4 selesai (endpoint + halaman `/predictions`), tetapi prediksi **`UNAVAILABLE`**: belum ada model yang lolos *promotion gate* karena dataset legal belum tersedia. Fitur menjadi aktif hanya bila dataset legal, EDA, dan evaluasi model memenuhi kriteria kelayakan dan pemilik proyek mengonfigurasi artefaknya.

- **Horizon 7 Hari (`DEFERRED`):** Prediksi akumulasi penjualan fisik 7 hari pertama pascarilis ($T_0$ s.d. $T_0+6$).
- **Horizon 30 Hari (`DEFERRED`):** Prediksi akumulasi penjualan fisik 30 hari pertama pascarilis ($T_0$ s.d. $T_0+29$). Penjualan bulan kalender tidak boleh dianggap sebagai penjualan 30 hari pertama pascarilis.
- **Target Terpisah & Anti-Leakage:** Kedua horizon diperlakukan terpisah dengan *cutoff* fitur $t \le T_0$.

---

## 4. Non-Functional Requirements (`RECOMMENDED`)

- **Kinerja:** Respons endpoint query/ranking `< 500 ms` dengan indexing PostgreSQL.
- **Skalabilitas Awal:** ~100 pengguna aktif (*read-heavy*) (`CONFIRMED`).
- **Kepatuhan ToS:** Mematuhi batas *rate limit* MusicBrainz (1 req/detik), *Development Mode* Spotify, dan kebijakan retensi YouTube API Services.

---

## 5. Status Implementasi Stage 2 (Desember 2026)

| Requirement | Status | Catatan |
| :--- | :--- | :--- |
| FR-1.1 Validasi input compare | Selesai | Backend (Pydantic, 422/404) + umpan balik UI (maks. 4, tanpa duplikat, UUID); backend tetap sumber kebenaran. |
| FR-1.2 Data hilang jujur | Selesai | API `null`; UI menampilkan **"Data Tidak Tersedia"**. |
| FR-1.3 Atribusi & timestamp | Selesai | Sumber, status data, dan `last_updated_at` per metrik; disclaimer Spotify & YouTube. |
| FR-1.4 UI states | Selesai | Skeleton, empty, error (+ coba lagi), dan state album tidak ditemukan. |
| Pencarian & seleksi album | Selesai | Pencarian *debounced* via `GET /albums?search=`; URL `/compare?ids=...` dapat dibagikan. |
| Metrik YouTube pada compare | **Disabled** | Ditampilkan sebagai "Integrasi dinonaktifkan" sampai compliance disetujui. |
| Top Albums This Month (halaman & API) | Selesai | Main vs Partial dalam tab terpisah, label `COMPLETE`/`PARTIAL SCORE`, metadata run, metodologi, filter periode & status. |
| Perhitungan ranking | **Blocked (`PENDING`)** | Engine (Percentile Rank, 50/50, Complete Data Default) diimplementasikan & diuji, tetapi job menolak berjalan sampai *tie handling*, *minimum cohort size*, dan metodologi skor Spotify diputuskan. |
| Main Ranking dengan data nyata | **Tidak dapat terisi saat ini** | Tanpa data YouTube tidak ada album yang memenuhi *Complete Data Default*; bobot 50/50 **tidak** diubah dan tidak ada ranking 50:50 palsu. |

**Risiko produk baru (`PENDING` keputusan pemilik):** Spotify menghapus `album.popularity` dan `artist.followers` dari Web API (changelog Feb 2026). Jika tidak tersedia untuk aplikasi proyek, sinyal Spotify juga kosong sehingga Partial Ranking pun tidak dapat terisi.

**Stage 3 (Des 2026):** Fitur *Album Sales Prediction* tetap tidak tersedia bagi pengguna. Riset ML dimulai, tetapi dataset penjualan fisik berlisensi tidak ditemukan (`NO-GO`); hanya pipeline riset offline yang dibangun. Tidak ada perubahan pada fitur Stage 2.

**Stage 4 (Des 2026):** Halaman `/predictions` memungkinkan pengguna memilih album, melihat informasi album (tanggal rilis/T0, tipe, jumlah track), melihat status & kualitas model per horizon, dan meminta prediksi 7 & 30 hari. Setiap hasil menampilkan estimasi, rentang p10–p90, versi model, waktu prediksi, dan disclaimer "estimasi model, bukan angka penjualan aktual". State loading, empty, error, model unavailable, dan data tidak cukup ditangani eksplisit. Karena tidak ada model, pengguna saat ini melihat state "Prediksi penjualan belum tersedia"; tidak ada angka contoh yang ditampilkan.
