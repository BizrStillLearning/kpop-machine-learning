import type { Metadata } from "next";
import { Poppins, Righteous } from "next/font/google";
import type { ReactNode } from "react";

import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";

import "./globals.css";

const heading = Righteous({ weight: "400", subsets: ["latin"], variable: "--font-heading" });
const body = Poppins({
  weight: ["400", "500", "600", "700"],
  subsets: ["latin"],
  variable: "--font-body",
});

export const metadata: Metadata = {
  title: { default: "K-pop ML — Grup, Album & Chart K-pop", template: "%s · K-pop ML" },
  description:
    "Jelajahi grup K-pop, katalog album beserta artwork, perbandingan album, dan chart bulanan berbasis data terverifikasi.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="id" className={`${heading.variable} ${body.variable}`}>
      <body className="flex min-h-dvh flex-col font-sans">
        <a
          href="#main"
          className="sr-only z-50 rounded-md bg-white px-3 py-2 text-sm font-medium text-brand-700 focus:not-sr-only focus:fixed focus:left-3 focus:top-3"
        >
          Lewati ke konten utama
        </a>
        <SiteHeader />
        <main id="main" className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:py-10">
          {children}
        </main>
        <SiteFooter />
      </body>
    </html>
  );
}
