import type { Metadata } from "next";
import type { ReactNode } from "react";

import { SiteHeader } from "@/components/site-header";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "K-pop Machine Learning", template: "%s · K-pop ML" },
  description:
    "Perbandingan album K-pop dan Digital Popularity / Engagement Ranking berbasis data terverifikasi.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="id">
      <body className="min-h-screen font-sans">
        <SiteHeader />
        <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">{children}</main>
        <footer className="mx-auto max-w-6xl px-4 pb-10 text-xs text-slate-400 sm:px-6">
          Data: MusicBrainz (CC0), Spotify Web API. YouTube Data API dinonaktifkan sampai tinjauan
          kepatuhan selesai. Kode sumber berlisensi MIT; lisensi tidak mencakup data pihak ketiga.
        </footer>
      </body>
    </html>
  );
}
