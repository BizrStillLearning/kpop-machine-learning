import type { Metadata } from "next";

import { AlbumsCatalog } from "@/components/albums/albums-catalog";

export const metadata: Metadata = { title: "Katalog Album" };

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export default async function AlbumsPage({
  searchParams,
}: {
  searchParams: Promise<{ artist_id?: string; artist_name?: string }>;
}) {
  const { artist_id, artist_name } = await searchParams;
  const artistId = artist_id && UUID.test(artist_id) ? artist_id : undefined;
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Katalog Album</h1>
        <p className="mt-1 text-sm text-slate-600">
          Album dan EP dari seluruh grup di katalog, dengan pencarian dan filter grup, tahun, serta
          tipe rilisan.
        </p>
      </header>
      <AlbumsCatalog
        // Remount when the URL filter changes (e.g. navigating from another group).
        key={artistId ?? "all"}
        initialArtistId={artistId}
        initialArtistName={artistId ? artist_name?.slice(0, 200) : undefined}
      />
    </div>
  );
}
