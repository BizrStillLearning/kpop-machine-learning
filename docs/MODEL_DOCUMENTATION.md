# Model Documentation — K-pop Machine Learning

> **Status Fitur (Des 2026):** Stage 3 — pipeline riset tersedia, **training `NO-GO`** karena dataset (§7). Stage 4 — **integrasi selesai** (§8), tetapi fitur prediksi **`UNAVAILABLE`** karena belum ada model yang lolos *promotion gate*. Fitur *Album Sales Prediction* (7 hari & 30 hari) tetap menjadi tujuan penelitian, tetapi **tidak diimplementasikan** pada Stage 1–2 hingga tersedia dataset legal yang memenuhi syarat.

Dokumen ini mendefinisikan spesifikasi masalah machine learning, variabel target, desain fitur, strategi pencegahan *data leakage*, serta keterbatasan model untuk fitur **Album Sales Prediction**.

---

## 1. Definisi Masalah (*Problem Definition*)

- **Tipe Masalah:** *Supervised Tabular Regression*.
- **Tujuan:** Memprediksi akumulasi penjualan album fisik K-pop pada dua jendela waktu pascarilis ($T_0$):
  1. **Model Horizon 7 Hari (`CONFIRMED`):** Memprediksi total penjualan fisik hari ke-1 s.d. ke-7 setelah rilis ($Y_{7d}$).
  2. **Model Horizon 30 Hari (`CONFIRMED`):** Memprediksi total penjualan fisik hari ke-1 s.d. ke-30 setelah rilis ($Y_{30d}$).
- **Pemisahan Model (`CONFIRMED`):** Kedua horizon dilatih dan dievaluasi sebagai **dua target terpisah** pada tahap awal. Hal ini mencegah asumsi rasio tetap antara penjualan minggu pertama dan bulan pertama (misalnya album dengan *fansign* berulang memiliki ekor penjualan hari ke-8 s.d. ke-30 yang lebih panjang).

---

## 2. Evaluasi Kelayakan Machine Learning (*Feasibility Analysis*)

### Hasil Audit Data Terbaru (`NO-GO` Sementara untuk EDA/Training)
Berdasarkan hasil audit pada [DATA_DOCUMENTATION.md](DATA_DOCUMENTATION.md):
1. **Target 7 Hari (`NO-GO` saat ini):** Meskipun definisi *first-week sales* (*Chodong* Hanteo) jelas secara domain, **belum ada dataset terbuka berlisensi jelas** dengan jumlah sampel memadai dan fitur pra-rilis terverifikasi ($t \le T_0$).
2. **Target 30 Hari (`NO-GO` saat ini):** Selain ketiadaan dataset terbuka, sumber publik bulanan (Circle/Hanteo Monthly) mengukur **bulan kalender**, bukan **30 hari pertama pascarilis** ($T_0$ s.d. $T_0+30$). Menyamakan keduanya akan merusak validitas target.
3. **Ketersediaan Fitur Audio:** Endpoint `audio-features` Spotify tidak tersedia pada aplikasi *Development Mode* (`403 Forbidden`), sehingga tidak dapat diandalkan sebagai fitur wajib.

> **Kesimpulan:** Tahap EDA dan pelatihan model **tidak boleh dimulai** sebelum sumber ground truth penjualan fisik yang sah, konsisten, dan berlisensi jelas tersedia. Tidak ada klaim akurasi atau pemilihan algoritma final yang dilakukan pada tahap ini.

---

## 3. Variabel Target & Transformasi (`RECOMMENDED`)

- **Distribusi Target:** Penjualan album K-pop sangat **right-skewed** (rentang dari ratusan kopi untuk artis *niche/rookie* hingga jutaan kopi untuk grup papan atas).
- **Rekomendasi Transformasi:** Menerapkan transformasi `log1p(y)` saat training (dan mengembalikan ke skala asli dengan `expm1(y_hat)` saat evaluasi/inferensi) agar model tidak hanya terfokus pada *outlier* jutaan kopi. Keputusan final penggunaan transformasi log akan divalidasi saat EDA (`PENDING`).

---

## 4. Kandidat Fitur (*Feature Selection & Engineering*)

Seluruh fitur wajib mematuhi **Aturan Cutoff Waktu ($t \le T_0$)**.

| Kategori | Contoh Fitur Kandidat | Ketersediaan & Catatan |
| :--- | :--- | :--- |
| **Riwayat Artis** | Penjualan 7d/30d album sebelumnya (`prev_album_sales_7d`), rata-rata historis artis (`artist_rolling_mean_sales`), tren pertumbuhan (`sales_growth_ratio`) | Sangat krusial; nilai kosong untuk artis *debut* ditangani eksplisit (`is_debut = True`) |
| **Profil Artis** | Tipe artis (boy group, girl group, soloist), tahun debut / usia karier saat rilis, kategori agensi (Big 4 vs Mid-tier vs Indie — perlu definisi objektif) | Tersedia dari metadata terkurasi / MusicBrainz |
| **Karakteristik Album** | Jenis rilis (Full Album, Mini Album/EP, Single Album), jumlah track, jumlah versi fisik/edisi jika tersedia | Berpengaruh pada daya beli kolektor/fandom |
| **Kalender Rilis** | Bulan rilis, kuartal, hari dalam minggu, jarak hari sejak rilis sebelumnya (`days_since_last_release`) | Menangkap efek musiman & kelelahan daya beli fandom |
| **Sinyal Pra-Rilis (Jika Timestamp Terverifikasi)** | Spotify `artist_followers` dan `artist_popularity` *sebelum* $T_0$; jumlah views teaser MV *sebelum* $T_0$ | **Hanya boleh dipakai jika memiliki snapshot historis pra-rilis yang valid** |

### Fitur yang Dilarang untuk Prediksi Saat Rilis ($T_0$)
- Spotify `album_popularity` atau `track_popularity` yang diambil **setelah** rilis.
- YouTube `viewCount` / `likeCount` MV utama yang diambil **setelah** hari ke-1 s.d. ke-30.
- Peringkat chart mingguan/bulanan pada periode target.

---

## 5. Pencegahan *Data Leakage* (`CONFIRMED`)

1. **Temporal Cutoff Ketat:** Semua fitur agregat historis (rata-rata penjualan artis, rata-rata penjualan agensi) dihitung hanya menggunakan album yang rilis **strictly before** ($< T_0$) album yang sedang diprediksi.
2. **Preprocessing di Dalam Pipeline:** Imputasi missing values, scaling, dan target/ordinal encoding wajib dibungkus dalam `sklearn.pipeline.Pipeline` dan hanya di-`fit` pada data *training fold*.
3. **Entity Grouping:** Jika artis yang sama memiliki banyak album, evaluasi juga perlu memeriksa apakah model hanya menghafal identitas artis atau mampu menggeneralisasi ke periode waktu baru.

---

## 6. Keterbatasan Model & Ketidakpastian (`CONFIRMED`)

Model prediksi tidak dapat menangkap faktor eksternal mendadak yang tidak tercatat dalam data historis pra-rilis, antara lain:
- Kampanye *fansign* / *video call event* yang diumumkan mendadak setelah rilis.
- Fenomena viral tak terduga di media sosial (TikTok/Reels/Shorts).
- Kendala produksi atau distribusi fisik (*restock delay* dari pabrik).
- Kontroversi atau perubahan formasi anggota tepat menjelang/saat rilis.

Oleh karena itu, setiap prediksi di UI wajib disertai **estimasi ketidakpastian** (berbasis error historis pada *validation/test set*) dan penjelasan bahwa angka tersebut adalah estimasi statistik, bukan kepastian pasar.

---

## 7. Status Stage 3 — ML Research (9 Desember 2026)

| Item | Status | Bukti |
| :--- | :--- | :--- |
| Dataset ground truth 7d / 30d | **`NO-GO`** | Audit ulang [DATA_DOCUMENTATION.md](DATA_DOCUMENTATION.md) §7 |
| EDA pada data nyata | **Belum dilakukan** (tidak ada dataset) | — |
| Model terlatih | **Tidak ada** | Tidak ada artefak; tidak ada klaim akurasi |
| Pipeline eksperimen (`ml/`) | **Selesai & diuji** (34 test, fixture sintetis) | [MODEL_TRAINING.md](MODEL_TRAINING.md) §6 |
| Integrasi API/frontend, `model_versions`, `predictions` | **Tidak dibuat** | Ruang lingkup Stage 4 |

### 7.1 Keputusan teknis yang diimplementasikan (`RECOMMENDED`)
- **Model terpisah per horizon** (sesuai §1 `CONFIRMED`). Pendekatan *multi-output* tidak digunakan: himpunan album dengan target 7d dan 30d bisa berbeda, aturan kelayakan riwayat berbeda per horizon (lihat di bawah), dan pemisahan sudah dikonfirmasi.
- **Kelayakan riwayat penjualan (penajaman §5.1):** penjualan album sebelumnya untuk horizon *h* hanya dipakai bila jendela targetnya **sudah selesai** sebelum $T_0$ (`prior_release + h hari <= T0`). Contoh: total 30 hari album yang rilis 20 hari sebelumnya belum diketahui saat $T_0$ → `NaN`.
- **Fitur yang diimplementasikan:** `track_count`, `career_days` (butuh `artist_debut_date`), `days_since_last_release`, `n_prior_releases`, `n_eligible_priors`, `is_debut`, `prev_log_sales`, `artist_mean_log_sales`, `release_month`, `release_dayofweek`, `album_type`, `artist_type`. Sinyal pra-rilis Spotify/YouTube **tidak** diimplementasikan karena tidak tersedia (DATA_DOCUMENTATION §7).
- `is_debut` relatif terhadap cakupan dataset: dataset yang tidak memuat diskografi lengkap akan salah menandai *comeback* sebagai debut (keterbatasan yang harus diaudit saat EDA).

> **Catatan Status Implementasi (Desember 2026):** Endpoint prediksi kini ada (Stage 4, §8). Tabel `model_versions`/`predictions` sengaja **tidak** dibuat. Tanpa dataset berlisensi tidak ada model, sehingga fitur tetap tidak menghasilkan prediksi.

---

## 8. Stage 4 — Integrasi Model (Desember 2026)

### 8.1 Model yang diintegrasikan
**Tidak ada.** Phase 3 tidak menghasilkan artefak (`ml/artifacts/` tidak ada; tidak ada `*.joblib` di repositori maupun mesin pengembang) karena tidak ada dataset berlisensi. Sesuai aturan proyek, **tidak ada model dummy, angka contoh, atau pelatihan ulang** untuk mengisi kekosongan ini. Yang dibangun adalah jalur *serving* lengkap yang otomatis aktif begitu artefak yang sah tersedia dan dikonfigurasi.

### 8.2 Arsitektur inferensi
| Lapisan | Modul | Tanggung jawab |
| :--- | :--- | :--- |
| Logika ML (dipakai bersama training) | `ml/kpop_ml/inference.py`, `features.build_inference_features` | Validasi & pemuatan artefak; konstruksi fitur dengan **kode yang sama** dengan training (`features._feature_rows`); target historis lewat `targets.build_targets` (hanya jendela rilis tepat, satu sumber). |
| Pemuatan & cache | `backend/app/ml/registry.py` | Memuat artefak sekali per proses (lazy + lock), mencatat status per horizon; hasil (termasuk penolakan) di-*cache* sampai restart. |
| Aturan bisnis | `backend/app/services/prediction.py` | Mengambil katalog artis + `sales_observations` dari PostgreSQL, memetakan tipe MusicBrainz, memanggil `kpop_ml`, membentuk respons. |
| HTTP | `backend/app/api/v1/predictions.py` | Validasi request, kode status. |

### 8.3 Syarat artefak bisa dilayani (`kpop_ml.inference.load_artifact`)
1. Path dikonfigurasi operator (`ML_MODEL_7D_PATH` / `ML_MODEL_30D_PATH`) — ini langkah aktivasi eksplisit.
2. `metadata.json` valid; `target_horizon` sama dengan horizon yang dikonfigurasi; `result_status = TRAINED`.
3. `feature_list` dan `feature_schema_version` sama dengan `kpop_ml` yang terpasang (`FEATURE_SCHEMA_VERSION = 1`, dicatat di metadata sejak `kpop_ml` 0.4.0).
4. `promotion_gate.eligible_for_phase4_review = true` dan `feature_cutoff_enforced = true` (MODEL_EVALUATION §4).
5. Versi scikit-learn runtime **sama persis** dengan `library_versions.scikit-learn`.
6. SHA-256 `model.joblib` sama dengan `artifact_sha256` (mendeteksi korupsi/pertukaran file; **bukan** jaminan keaslian — joblib adalah pickle, muat hanya dari direktori tepercaya).

### 8.4 Fitur saat inferensi
- $T_0$ = `albums.release_date`. Riwayat = album lain dari artis yang sama dengan tanggal rilis < $T_0$; album tanpa tanggal tidak dapat ditempatkan dalam waktu dan tidak dipakai.
- Penjualan historis hanya dari `sales_observations` dengan `chart_source` = `target_source` model dan jendela tepat $[T_0, T_0+h-1]$; observasi album yang diprediksi **selalu dibuang** (diuji).
- Pemetaan tipe (`RECOMMENDED`, harus sama dengan ekspor dataset training): MusicBrainz `album→full`, `ep→mini`, `single→single`, `broadcast/other→other`; artis `group→group`, `person→soloist`, lainnya `other`.
- Wajib: tanggal rilis, tipe album; artis dengan rilis sebelumnya wajib punya observasi penjualan sumber target untuk minimal satu rilis tersebut, jika tidak → `INSUFFICIENT_DATA / SALES_HISTORY_MISSING` (model tidak menebak riwayat yang hilang).
- Opsional: `track_count`, `artist_type`, `artist_debut_date` — diimputasi oleh pipeline seperti saat training dan dilaporkan ke pengguna.
- Prediksi = `expm1(max(log_pred, 0))`; rentang = `expm1(log_pred + q)` dengan `q` = kuantil p10/p90 residual log validasi.

### 8.5 Keterbatasan integrasi
- Selama `sales_observations` kosong, hanya album **debut** (menurut cakupan katalog) yang dapat diprediksi bahkan setelah model tersedia.
- `is_debut` dan jumlah rilis sebelumnya bergantung pada kelengkapan diskografi di katalog (watchlist MusicBrainz, tipe rilis `album,ep` secara default).
- Model berlabel `RESEARCH_ONLY`; status "siap produksi" tidak diklaim.
