# AGENTS.md — Panduan Kerja Agen AI & Kontributor Teknis

Dokumen ini menetapkan aturan operasional, batasan arsitektur, dan standar kualitas bagi setiap agen AI maupun kontributor manusia yang bekerja di repositori **K-pop Machine Learning**.

---

## 1. Konteks & Prioritas Proyek (`CONFIRMED`)

- **Fokus:** Portfolio teknis, riset machine learning yang dapat dipertanggungjawabkan, transparansi data, dan kesiapan open source.
- **Skala Awal:** ~100 pengguna (hindari *over-engineering* seperti microservices atau infrastruktur kompleks yang tidak diperlukan).
- **Ruang Lingkup MVP (Tepat 3 Fitur):**
  1. Album Sales Prediction (horizon 7 hari & 30 hari sebagai target terpisah).
  2. Album Comparison.
  3. Top Albums This Month.

---

## 2. Aturan Keras (*Hard Rules*) untuk Agen & Pengembang

1. **Jangan Memperluas Ruang Lingkup MVP:** Jangan menambahkan fitur di luar 3 fitur utama tanpa persetujuan eksplisit pemilik proyek.
2. **Jangan Mengarang Data atau API:**
   - Jangan membuat dataset sintetis/palsu dan menyajikannya sebagai data penjualan asli.
   - Jangan mengarang endpoint API eksternal yang tidak ada (Circle Chart dan Hanteo Chart **tidak** memiliki public API).
   - Jangan melakukan *web scraping* otomatis tanpa izin terhadap situs yang melarangnya dalam ToS.
3. **Kejujuran Metrik Eksternal:**
   - Jangan pernah menyebut `Spotify popularity score` sebagai jumlah streaming aktual.
   - Jangan pernah menyamakan `YouTube views` dengan penjualan album fisik.
   - Jangan mencampur angka `Hanteo Chart` (B2C retail) dan `Circle Chart` (B2B shipments) dalam satu target atau perbandingan tanpa label pemisah yang jelas.
4. **Pencegahan Data Leakage:**
   - Model prediksi saat rilis ($T_0$) dilarang keras menggunakan fitur yang berasal dari waktu setelah $T_0$.
   - Validasi ML wajib menggunakan *temporal split*, bukan *random split*.
5. **Kebijakan Ranking Bulanan:**
   - Bobot `60% / 25% / 15%` masih berstatus `RECOMMENDED` (belum disetujui).
   - Jangan otomatis mengisi data hilang dengan `0` atau mendistribusikan ulang bobot tanpa kebijakan yang telah disetujui dan terdokumentasi.
6. **Kepatuhan ToS YouTube:** Jangan menyimpan data API YouTube melampaui batas 30 hari tanpa mekanisme *refresh* atau kepatuhan audit resmi.

---

## 3. Konvensi Dokumentasi

- Seluruh dokumentasi proyek ditulis dalam **Bahasa Indonesia** teknis yang ringkas, konsisten, dan mempertahankan istilah teknis asli bila diperlukan.
- Pisahkan secara tegas status keputusan menggunakan label: `CONFIRMED`, `RECOMMENDED`, `PENDING`, dan `NOT APPLICABLE`.
- Setiap perubahan arsitektur, skema database, atau metodologi ML wajib memperbarui dokumen terkait di folder `docs/`.

---

## 4. Tahapan Sebelum Implementasi (`CONFIRMED`)

Implementasi kode aplikasi (`frontend/`, `backend/`, `ml/`), instalasi dependencies, pembuatan database, maupun training model **tidak boleh dimulai** sebelum seluruh dokumentasi di `docs/` ditinjau dan disetujui secara eksplisit oleh pemilik proyek.
