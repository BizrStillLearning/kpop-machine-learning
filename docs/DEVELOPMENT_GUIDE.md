# Development Guide — K-pop Machine Learning

Dokumen ini menjadi panduan standar bagi pengembang dan kontributor ketika tahap implementasi dimulai setelah persetujuan dokumen discovery.

> **Status:** Panduan persiapan (`RECOMMENDED`). Jangan menginisialisasi proyek atau menulis kode sebelum tahap discovery disetujui.

---

## 1. Rencana Struktur Repositori (`RECOMMENDED`)

Struktur monorepo modular yang memisahkan frontend, backend, pipeline ML, dan dataset:

```text
kpop-machine-learning/
├── README.md
├── docs/                       # Seluruh dokumentasi teknis & produk
├── frontend/                   # Aplikasi Next.js + TypeScript + Tailwind CSS
├── backend/                    # API FastAPI, skema Pydantic, model loader, DB models
├── ml/                         # Pipeline offline: ingestion, EDA, feature engineering, training, eval
├── data/                       # (Di-gitignore untuk file besar) raw/ dan processed/
├── models/                     # (Di-gitignore untuk biner besar) model artifacts .joblib + metadata.json
└── infra/                      # Konfigurasi Docker / database migrations (Alembic)
```

---

## 2. Standar Kualitas Kode & Reproducibility (`RECOMMENDED`)

### Python (Backend & ML)
- **Versi Python:** Python 3.11+ (`RECOMMENDED`).
- **Linting & Formatting:** `ruff` untuk linting/formatting cepat dan `mypy` untuk *type checking* pada layer backend.
- **Testing:** `pytest` untuk unit test logika preprocessing, pencegahan *data leakage* (memastikan fitur pascarilis ditolak), dan contract test endpoint FastAPI.
- **Pinning Dependency:** Gunakan `pyproject.toml` dan lockfile (`uv.lock` atau `poetry.lock` / `requirements.txt` ter-pin) agar versi `scikit-learn` dan `joblib` konsisten antara training dan serving.

### TypeScript (Frontend)
- **Linting & Formatting:** ESLint + Prettier dengan `strict: true` di `tsconfig.json`.
- **Testing:** Unit test komponen/utilitas kritis dan verifikasi tipe respons API.

---

## 3. Aturan Pengelolaan Data & Secrets (`CONFIRMED`)

1. **Larangan Commit Secrets:** File `.env`, Spotify `CLIENT_SECRET`, YouTube `API_KEY`, dan kredensial PostgreSQL **dilarang keras** masuk ke Git. Gunakan `.env.example` sebagai template.
2. **Larangan Commit Dataset Berlisensi Terbatas:** Jangan mem-push dataset mentah pihak ketiga ke repositori publik jika lisensinya tidak mengizinkan redistribusi (misalnya data mentah Hanteo/Circle).
3. **Kesiapan Open Source:** Seluruh kode baru wajib mengikuti gaya penulisan bersih, memiliki docstring yang jelas, serta mencantumkan atribusi sumber data yang digunakan.

---

## 4. Alur Kerja Git (*Git Workflow*) (`RECOMMENDED`)

- Gunakan *feature branches* (`feat/<nama-fitur>`, `fix/<nama-bug>`, `docs/<topik>`) sebelum merge ke `main`.
- Setiap perubahan skema database wajib disertai skrip migrasi Alembic yang dapat di-*rollback*.
- Setiap perubahan pada pipeline fitur atau model ML wajib memperbarui dokumentasi terkait (`MODEL_DOCUMENTATION.md`, `MODEL_EVALUATION.md`) dan mencatat skor perbandingan terhadap baseline.
