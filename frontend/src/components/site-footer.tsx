import Link from "next/link";

import { NAV_ITEMS } from "@/lib/nav";

export function SiteFooter() {
  return (
    <footer className="mt-12 bg-ink text-slate-300">
      <div className="mx-auto grid max-w-7xl gap-8 px-4 py-10 sm:px-6 md:grid-cols-[1.5fr_1fr]">
        <div className="space-y-3">
          <p className="font-display text-xl text-white">
            K-pop <span className="text-accent-400">ML</span>
          </p>
          <p className="max-w-md text-sm leading-relaxed">
            Data katalog dari MusicBrainz (CC0), artwork dari Cover Art Archive, dan Spotify Web API
            bila tertaut. Data YouTube dinonaktifkan sampai tinjauan kepatuhan selesai. Data yang
            tidak tersedia ditandai, tidak pernah diisi 0.
          </p>
          <p className="text-xs text-slate-400">
            Kode sumber berlisensi MIT; lisensi tidak mencakup data pihak ketiga.
          </p>
        </div>
        <nav aria-label="Navigasi footer">
          <ul className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm">
            {NAV_ITEMS.map((item) => (
              <li key={item.href}>
                <Link href={item.href} className="hover:text-white">
                  {item.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </div>
    </footer>
  );
}
