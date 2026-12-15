import type { Metadata } from "next";

import { GroupsDirectory } from "@/components/groups/groups-directory";
import { PageHeader } from "@/components/ui";
import type { Generation, GroupCategory } from "@/lib/types";

export const metadata: Metadata = { title: "Direktori Grup K-pop" };

const GENERATIONS: Generation[] = ["gen3", "gen4", "gen5"];
const CATEGORIES: GroupCategory[] = ["boy_group", "girl_group", "coed_group"];

export default async function GroupsPage({
  searchParams,
}: {
  searchParams: Promise<{ generation?: string; category?: string }>;
}) {
  const { generation, category } = await searchParams;
  const gen = GENERATIONS.find((g) => g === generation);
  const cat = CATEGORIES.find((c) => c === category);
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Direktori" title="Grup K-pop">
        Boy group, girl group, dan co-ed group generasi 3–5 dari katalog MusicBrainz, lengkap dengan
        member, album, dan tautan resmi bila tersedia.
      </PageHeader>
      <GroupsDirectory key={`${gen}-${cat}`} initialGeneration={gen} initialCategory={cat} />
    </div>
  );
}
