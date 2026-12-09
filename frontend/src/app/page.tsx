import Link from "next/link";

import { SystemStatus } from "@/components/system-status";
import { Card } from "@/components/ui";

const FEATURES = [
  {
    href: "/compare",
    title: "Bandingkan Album",
    body: "Bandingkan 2–4 album berdampingan: metadata, Spotify popularity, dan status kesegaran data dari setiap sumber.",
  },
  {
    href: "/rankings",
    title: "Top Albums Bulan Ini",
    body: "Digital Popularity / Engagement Ranking (50% Spotify, 50% YouTube) — bukan ranking penjualan fisik.",
  },
  {
    href: "/predictions",
    title: "Prediksi Penjualan",
    body: "Estimasi penjualan fisik 7 & 30 hari pertama dari model ML — aktif hanya jika model lolos evaluasi; bukan angka aktual.",
  },
] as const;

export default function HomePage() {
  return (
    <div className="space-y-8">
      <section className="max-w-3xl">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">
          Analitik album K-pop yang jujur terhadap datanya
        </h1>
        <p className="mt-3 text-slate-600">
          Setiap metrik ditampilkan bersama sumber, status, dan waktu pembaruannya. Data yang tidak
          tersedia ditandai secara eksplisit — tidak pernah diisi dengan 0.
        </p>
      </section>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-[1fr_1fr_1fr_20rem]">
        {FEATURES.map((f) => (
          <Link key={f.href} href={f.href} className="group">
            <Card className="h-full p-5 transition-colors group-hover:border-brand-500">
              <h2 className="font-semibold text-slate-900 group-hover:text-brand-700">
                {f.title} →
              </h2>
              <p className="mt-2 text-sm text-slate-600">{f.body}</p>
            </Card>
          </Link>
        ))}
        <SystemStatus />
      </div>
    </div>
  );
}
