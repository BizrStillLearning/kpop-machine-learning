# Design System — K-pop ML (Desember 2026)

Identitas visual: portal fandom K-pop yang modern dan energik, tetapi bersih. Artwork album menjadi elemen visual utama. Implementasi ada di `frontend/src/app/globals.css` (token) dan `frontend/src/components/` (komponen).

## 1. Proses
Arah desain disusun dengan skill **UI UX Pro Max** (`~/.claude/skills/ui-ux-pro-max`):
1. `search.py "kpop fandom music entertainment discovery" --design-system` menghasilkan pola *Hero + section konten*, pasangan font *Righteous + Poppins* ("Music/Entertainment"), dan checklist pra-rilis. Palet oranye yang disarankan generator **tidak** dipakai, karena pemilik proyek menetapkan arah ungu/pink.
2. Pencarian domain:
   - `color "music streaming entertainment purple"`: referensi palet musik gelap/ungu.
   - `style "vibrant music entertainment"`: Vibrant & Block-based dan Aurora UI. Dipakai terbatas: gradient hanya di hero, tidak di setiap komponen.
   - `chart "ranking"`: bar horizontal, label langsung, dan tabel sebagai alternatif aksesibel.
   - `--stack nextjs "fonts"`: memakai `next/font` (self-hosted, tanpa layout shift).
3. Checklist skill §1–§3 (aksesibilitas, interaksi, performa) dipakai sebagai review akhir.

## 2. Warna
| Peran | Token Tailwind | Hex | Pemakaian |
| :--- | :--- | :--- | :--- |
| Primary | `brand-500` | `#6C3BCE` (Deep Purple) | Tombol utama, bar grafik, focus ring |
| Primary teks | `brand-700` | `#4A2693` | Link dan angka chart di atas putih (kontras ≥ 4,5:1) |
| Secondary | `brand-400` / `brand-300` | `#A855F7` / `#C4B5FD` | Gradient hero, teks di atas navy (lavender) |
| Accent | `accent-500` / `accent-400` | `#FF2E88` / `#FF4FA3` | Aksen dekoratif (logo, gradient, bar) — bukan teks kecil |
| Accent teks | `accent-700` | `#B80F5C` | Eyebrow, peringkat 1–3, badge kategori |
| Info dekoratif | `electric` | `#4D8DFF` | Cadangan; tidak dipakai untuk teks |
| Background | `canvas` | `#FAF8FF` | Latar halaman |
| Surface | `white` | `#FFFFFF` | Kartu |
| Ink / teks | `ink` | `#111126` (Dark Navy) | Teks utama, header, footer, hero |
| Teks sekunder | `slate-600` / `slate-500` | — | Deskripsi dan metadata |
| Border | `slate-200/80`, `brand-200` | — | Kartu, empty state |
| Status | `emerald` / `amber` / `rose` | — | Sukses / peringatan / error, selalu disertai teks |

Pasangan teks yang dipakai memenuhi WCAG AA 4,5:1. Pink dan electric blue tidak dipakai untuk teks kecil di atas putih.

## 3. Tipografi
- Heading: **Righteous** (`font-display`), untuk judul halaman, section, nama grup, dan angka chart.
- Body: **Poppins** 400–700 (`font-sans`). Ukuran dasar 16px; input `text-base` di mobile supaya iOS tidak auto-zoom.
- Keduanya dimuat lewat `next/font/google` (self-hosted saat build).

## 4. Bentuk, bayangan, spasi
- Radius: kartu `rounded-2xl`, hero `rounded-3xl`, tombol dan badge `rounded-full`.
- Bayangan: `shadow-card` (default) dan `shadow-lift` (hover / hero).
- Spasi: kelipatan 4px; antar section beranda `space-y-14`; kontainer `max-w-7xl`.
- Gerak: hover `translate-y` 0,5–1 dan transisi 200ms. Semua animasi dimatikan saat `prefers-reduced-motion`.

## 5. Komponen
| Komponen | File |
| :--- | :--- |
| Navbar (navy, menu mobile < `lg`), skip link | `site-header.tsx`, `app/layout.tsx` |
| Footer | `site-footer.tsx` |
| PageHeader, SectionHeader, ButtonLink, Pagination, CardGridSkeleton, Card, Badge, EmptyState, ErrorState, Notice, ScoreBar, `fieldClass`/`labelClass` | `ui.tsx` |
| AlbumCover (skeleton, fallback "No cover", hanya URL https) | `album-cover.tsx` |
| AlbumCard, GroupCard | `cards.tsx` |
| Hero artwork, Rilisan terbaru, Grup terbaru, teaser Top Albums | `home/home-sections.tsx` |

Cover kartu grup memakai artwork album terbaru milik grup itu sendiri (`latest_album_cover_url` dari API), karena gambar artis dari Spotify belum tersedia. Artwork tidak pernah dipinjam dari album atau grup lain.

## 6. Responsif & aksesibilitas
- Breakpoint Tailwind: `sm` 640, `md` 768, `lg` 1024, `xl` 1280. Navbar penuh mulai `lg`; di bawahnya memakai menu hamburger 44×44px.
- Target sentuh minimal 44px (`min-h-11`) untuk tombol, field, dan pagination.
- Focus ring `outline-brand-500` di semua elemen interaktif; tersedia skip link "Lewati ke konten utama".
- Gambar berbentuk persegi (`aspect-square`), dengan alt berisi nama album atau grup.
- Diverifikasi lewat screenshot Edge headless di lebar 1440px, 504px, dan 375px.
