import type { Metadata } from "next";

import { RankingsView } from "@/components/rankings/rankings-view";
import { Badge } from "@/components/ui";

export const metadata: Metadata = { title: "Top Albums Bulan Ini" };

export default function RankingsPage() {
  return (
    <div className="space-y-6">
      <header>
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Top Albums Bulan Ini
          </h1>
          <Badge tone="neutral">Bukan ranking penjualan fisik</Badge>
        </div>
        <p className="mt-1 text-sm text-slate-600">
          Digital Popularity / Engagement Ranking: seluruh katalog yang dipantau, bobot 50% Spotify
          dan 50% YouTube, dinormalisasi dengan Percentile Rank.
        </p>
      </header>
      <RankingsView />
    </div>
  );
}
