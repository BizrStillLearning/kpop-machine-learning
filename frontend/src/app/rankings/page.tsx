import type { Metadata } from "next";

import { RankingsView } from "@/components/rankings/rankings-view";
import { Badge, PageHeader } from "@/components/ui";

export const metadata: Metadata = { title: "Top Albums Bulan Ini" };

export default function RankingsPage() {
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Chart bulanan"
        title="Top Albums Bulan Ini"
        actions={<Badge tone="neutral">Bukan ranking penjualan fisik</Badge>}
      >
        Digital Popularity / Engagement Ranking: seluruh katalog yang dipantau, bobot 50% Spotify
        dan 50% YouTube, dinormalisasi dengan Percentile Rank.
      </PageHeader>
      <RankingsView />
    </div>
  );
}
