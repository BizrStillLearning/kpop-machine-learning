import type { Metadata } from "next";

import { GroupsDirectory } from "@/components/groups/groups-directory";

export const metadata: Metadata = { title: "Direktori Grup K-pop" };

export default function GroupsPage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Direktori Grup K-pop
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Grup generasi 3, 4, dan 5 dari katalog MusicBrainz, dengan tautan Spotify dan channel
          YouTube bila tersedia.
        </p>
      </header>
      <GroupsDirectory />
    </div>
  );
}
