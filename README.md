# K-pop Machine Learning

Platform machine learning dan analitik untuk menganalisis performa album K-pop menggunakan data historis penjualan fisik, model machine learning, serta metrik dari platform musik eksternal yang dapat diverifikasi.

> **Status Proyek:** Tahap Discovery & Dokumentasi (`CONFIRMED`). Belum ada source code aplikasi, database aktual, atau model terlatih yang dibuat pada tahap ini.

---

## Tujuan Proyek

- Membangun portfolio yang menunjukkan kemampuan praktis di bidang machine learning dan full-stack development.
- Mengeksplorasi penerapan machine learning pada industri musik K-pop secara metodologis.
- Menggunakan sumber data yang dapat diverifikasi, transparan, dan patuh terhadap lisensi.
- Merancang arsitektur yang mudah dipelihara, modular, dan siap dikembangkan menjadi proyek open source di masa mendatang.
- Target skala awal sekitar 100 pengguna (fokus penelitian dan portfolio, bukan platform komersial skala besar).

---

## Ruang Lingkup MVP (`CONFIRMED`)

MVP dibatasi secara ketat pada tiga fitur utama:

1. **Album Sales Prediction** — Memprediksi akumulasi penjualan album fisik K-pop untuk horizon **7 hari** dan **30 hari** pertama setelah perilisan sebagai dua target prediksi terpisah.
2. **Album Comparison** — Membandingkan dua album atau lebih berdasarkan metadata, penjualan fisik, riwayat performa, serta metrik Spotify dan YouTube yang dapat diverifikasi.
3. **Top Albums This Month** — Sistem ranking album bulanan gabungan (penjualan fisik, Spotify, YouTube) dengan metodologi transparan, membedakan ranking *month-to-date* (sementara) dan *finalized* (final).

---

## Usulan Technology Stack (`RECOMMENDED`)

| Layer | Teknologi Usulan | Status |
| :--- | :--- | :--- |
| **Frontend** | Next.js, TypeScript, Tailwind CSS | `RECOMMENDED` |
| **Backend API** | Python, FastAPI | `RECOMMENDED` |
| **Machine Learning** | Python, Pandas, NumPy, Scikit-learn | `RECOMMENDED` |
| **Database** | PostgreSQL | `RECOMMENDED` |
| **Model Storage** | Joblib (file-based artifacts) | `RECOMMENDED` |
| **Dataset Storage** | CSV dan/atau Parquet | `RECOMMENDED` |

Detail evaluasi dan *trade-off* setiap teknologi tersedia di [docs/TECH_STACK.md](docs/TECH_STACK.md).

---

## Struktur Dokumentasi

Seluruh perencanaan proyek sebelum tahap implementasi terdokumentasi di folder `docs/`:

| Dokumen | Deskripsi Singkat |
| :--- | :--- |
| [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md) | Latar belakang, tujuan, ruang lingkup, pemangku kepentingan, dan risiko utama |
| [docs/PRD.md](docs/PRD.md) | Product Requirements Document untuk 3 fitur MVP, user flows, dan non-functional requirements |
| [docs/SYSTEM_ARCHITECTURE.md](docs/SYSTEM_ARCHITECTURE.md) | Arsitektur sistem, aliran data, pemisahan ML offline vs online serving |
| [docs/TECH_STACK.md](docs/TECH_STACK.md) | Evaluasi teknologi usulan, trade-off, dan alternatif |
| [docs/DATA_DOCUMENTATION.md](docs/DATA_DOCUMENTATION.md) | Riset sumber data (Circle, Hanteo, Spotify, YouTube, MusicBrainz, Kaggle), lisensi, dan batasan |
| [docs/MODEL_DOCUMENTATION.md](docs/MODEL_DOCUMENTATION.md) | Spesifikasi masalah ML, target, fitur, pencegahan data leakage, dan keterbatasan |
| [docs/MODEL_TRAINING.md](docs/MODEL_TRAINING.md) | Alur kerja training, temporal validation, preprocessing, dan model versioning |
| [docs/MODEL_EVALUATION.md](docs/MODEL_EVALUATION.md) | Metrik evaluasi, strategi baseline, analisis error, dan kriteria kelayakan |
| [docs/API_SPECIFICATION.md](docs/API_SPECIFICATION.md) | Rancangan kontrak REST API FastAPI untuk seluruh fitur MVP |
| [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) | Rancangan skema PostgreSQL, relasi entitas, indexing, dan integritas data |
| [docs/DEVELOPMENT_GUIDE.md](docs/DEVELOPMENT_GUIDE.md) | Standar pengembangan, struktur repositori rencana, alur kerja, dan aturan kontribusi |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Rencana deployment, environment, manajemen model artifact, dan monitoring awal |
| [docs/AGENTS.md](docs/AGENTS.md) | Panduan kerja, batasan, dan standar bagi agen AI maupun kontributor teknis |

---

## Konvensi Status Keputusan

Seluruh dokumentasi menggunakan empat label status berikut secara konsisten:

- **`CONFIRMED`**: Keputusan yang sudah ditetapkan secara eksplisit oleh pemilik proyek.
- **`RECOMMENDED`**: Usulan teknis atau metodologis dari tim yang masih memerlukan peninjauan dan persetujuan.
- **`PENDING`**: Keputusan atau informasi penting yang belum terselesaikan atau belum dapat diverifikasi.
- **`NOT APPLICABLE`**: Hal yang tidak berlaku pada cakupan proyek saat ini.
