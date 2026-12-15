# Metadata Katalog: Definisi, Sumber, dan Status Verifikasi

Dokumen ini menjelaskan arti setiap field metadata grup dan album, asal nilainya, dan sejauh mana nilai itu sudah diverifikasi. Audit dilakukan 15 Desember 2026 (branch `fix/kpop-metadata-accuracy`).

## 1. Prinsip

- **Belum ada field yang diverifikasi ke sumber resmi** (situs agensi atau pengumuman resmi). Semua nilai katalog berasal dari MusicBrainz, database komunitas dengan lisensi CC0. Karena itu, API tidak memiliki nilai `VERIFIED`.
- Nilai yang tidak ada disimpan dan ditampilkan sebagai kosong atau "tidak diketahui". Nilai kosong tidak diganti dengan nilai default.
- Nilai turunan (generasi) diberi tanda `INFERRED` dan tidak ditampilkan sebagai fakta resmi.
- Bila sumber tidak sepakat, nilai dibiarkan kosong. Aplikasi tidak memilih salah satu secara sepihak (lihat §3).

## 2. Tingkat Verifikasi (`provenance` di API grup)

| Nilai | Arti |
| :--- | :--- |
| `SOURCE_REPORTED` | Dinyatakan oleh sumber (MusicBrainz). Belum dicek ke sumber resmi |
| `INFERRED` | Diturunkan oleh aplikasi ini (contoh: generasi dari tahun debut) |
| `MISSING` | Sumber tidak punya nilai |

Setiap item `GET /api/v1/groups` dan detail grup membawa `provenance` untuk `status`, `debut_year`, `group_category`, `labels`, dan `generation`. Setiap entri berisi `verification` dan `source`. Respons juga membawa `metadata_note`.

## 3. Field Grup

| Field | Nilai | Sumber | Catatan |
| :--- | :--- | :--- | :--- |
| `status` | `disbanded`, `no_end_recorded`, `unknown` | *life-span* MusicBrainz (`ended`) | MusicBrainz hanya mencatat tanggal bubar. Hiatus dan aktivitas tidak dicatat. Grup tanpa tanggal akhir diberi `no_end_recorded` ("Tidak tercatat bubar"), **bukan** "Aktif", karena bisa saja sedang hiatus. Status grup tidak diturunkan dari status member |
| `group_category` | `boy_group`, `girl_group`, `coed_group`, `null` | (1) teks *disambiguation* MusicBrainz; (2) jika tidak ada, *tag* komunitas MusicBrainz yang hanya menunjuk satu kategori (vote > 0) | `group_category_source` mencatat asalnya (`musicbrainz_disambiguation` / `musicbrainz_tag`). Tag yang saling bertentangan menghasilkan `null` |
| `generation` | `gen3`, `gen4`, `gen5`, `null` | Diturunkan dari `debut_year` | Konvensi industri, bukan klasifikasi resmi (`INFERRED`) |
| `debut_year` | tahun | *life-span begin* MusicBrainz | Tanggal parsial tidak dilengkapi dengan tanggal karangan |
| `current_labels` | daftar nama | Relasi `recording contract` MusicBrainz yang belum berakhir | Diurutkan alfabetis. **Label rekaman belum tentu agensi manajemen** (lihat §4) |
| `label_relations` (detail) | daftar relasi | Semua relasi label MusicBrainz | Termasuk `relation_type`, `begin`, `end`, `relation_status` (`current`/`former`), dan tautan label MusicBrainz |

## 4. Aturan Label dan Agensi

- Field lama `agency_name` (diisi dengan label *recording contract* aktif yang paling awal) **tidak lagi dikirim API**. Kolomnya tetap ada di database, karena data yang ada tidak dihapus. Alasannya: label kontrak rekaman tidak sama dengan agensi. Hasil audit menunjukkan field ini menyesatkan, misalnya:
  - BTS → "Def Jam Recordings" (label AS)
  - TOMORROW X TOGETHER → "Republic Records"
  - ATEEZ → "NIPPONOPHONE" (label Jepang)
  - GOT7 → "Warner Music Korea"
- Label disimpan per MBID label (`artist_label_relations.label_mbid`). Karena itu, variasi ejaan atau singkatan tidak membuat rekaman ganda, dan nama ditampilkan persis sesuai MusicBrainz.
- Label yang sudah berakhir (`ended`) disebut "Sebelumnya", tidak pernah "saat ini". Contoh BTS: BigHit Entertainment (2013-06-12 – 2021-03-31) tercatat sebagai label sebelumnya, BIGHIT MUSIC (sejak 2021-03-31) sebagai label saat ini.
- Label grup tidak diturunkan ke member, dan label member solo tidak digabung ke grup. Relasi hanya disimpan untuk artis yang diimpor sebagai grup.
- **Belum didukung:** agensi pada saat rilis album tertentu. Skema belum menautkan album ke label, dan MusicBrainz menyimpan label per *release*, bukan per agensi. Belum diimplementasikan.

## 5. Field Album

| Field | Sumber | Catatan |
| :--- | :--- | :--- |
| `title` | Judul *release group* MusicBrainz | Ejaan, kapitalisasi, dan tanda baca dipertahankan. Hanya spasi yang dinormalisasi (NFC, spasi ganda). Judul tidak diterjemahkan |
| `title_disambiguation` | *Disambiguation* release group MusicBrainz (contoh: `Japanese version`) | Membedakan release group yang judulnya sama. **Tidak** digabung ke judul |
| `release_type` | *Primary type* MusicBrainz: `album`, `ep` | Label UI: "Album" dan "EP / Mini Album". Tidak pernah ditebak dari jumlah lagu. Release group yang punya *secondary type* (compilation, live, soundtrack/OST, remix) tidak diimpor ke katalog. *Single album* dan *digital single* tidak diimpor (tipe default `album,ep`) |
| `release_date` | *first-release-date* release group | Tanggal parsial disimpan `NULL` |
| `cover_image_url` | Cover Art Archive (atau Spotify bila tertaut) | Tidak pernah dipinjam dari album lain |
| Identitas | `musicbrainz_release_group_id` (unik) → `musicbrainz_release_id` (unik) → `spotify_album_id` (unik) | Kunci deduplikasi: sinkron ulang memperbarui baris yang sama |
| Artis | *Artist credit* utama release group | Rilisan solo member atau rilisan di mana grup hanya *featuring* tidak dimasukkan ke grup |

Judul ganda untuk artis yang sama **bukan** duplikat bila release group-nya berbeda. Contoh hasil audit: iKON "WELCOME BACK" (3 release group, salah satunya *Japanese version*), TREASURE "THE FIRST STEP : TREASURE EFFECT" (versi Jepang), dan DKB "Rebel" (EP 2022) vs "REBEL" (album 2023). Baris-baris ini tidak digabung.

## 6. Metodologi Audit (15 Des 2026)

1. Menelusuri setiap field dari MusicBrainz ke ingestion, database, API, lalu UI.
2. Memeriksa seluruh 628 grup dan 1.706 album di database lokal, termasuk sampel Gen 3–5, boy group dan girl group, dari banyak agensi.
3. Menjalankan ulang sinkronisasi katalog grup (628 diproses, 0 gagal) dan katalog album dari MusicBrainz untuk mengisi field provenance baru.
4. Mengecek judul ganda langsung ke API MusicBrainz (*disambiguation* release group).

## 7. Keterbatasan dan Data yang Belum Terverifikasi

- **Semua** 628 grup dan seluruh album berstatus `SOURCE_REPORTED` atau `MISSING`. Tidak ada yang diverifikasi ke situs agensi atau pengumuman resmi. Katalog **tidak** boleh dianggap sudah terverifikasi.
- Hiatus tidak dapat dibedakan dari aktif, karena tidak ada sumber terstruktur yang mencatatnya.
- Spotify tidak dipakai untuk verifikasi, karena credential ditolak (`invalid_client`).
- Tag komunitas MusicBrainz dapat salah. Pengecekan sampel (ATEEZ, BLACKPINK, GOT7, aespa, NewJeans, KARD = co-ed, dan lainnya) sesuai, tetapi tidak semua grup dicek.
- Tidak ada judul resmi berbahasa Inggris atau berbahasa asli yang terpisah. MusicBrainz menyimpan satu judul per release group.
- Angka cakupan terbaru ada di laporan task dan dapat dihitung ulang dengan query di §8.

## 8. Query Pemeriksaan

```sql
-- sumber kategori grup
SELECT group_category_source, count(*) FROM artists
WHERE catalog_synced_at IS NOT NULL AND artist_type = 'group' GROUP BY 1;
-- grup dengan lebih dari satu label rekaman aktif
SELECT count(*) FROM (SELECT artist_id FROM artist_label_relations
  WHERE NOT ended AND relation_type = 'recording contract'
  GROUP BY 1 HAVING count(DISTINCT label_mbid) > 1) x;
-- album dengan judul sama untuk artis yang sama
SELECT artist_id, lower(title), count(*) FROM albums GROUP BY 1, 2 HAVING count(*) > 1;
```
