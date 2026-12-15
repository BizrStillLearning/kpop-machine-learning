"use client";

import Link from "next/link";

import { api } from "@/lib/api";
import { formatMonth, formatScore } from "@/lib/format";
import { useApi } from "@/lib/use-api";

import { AlbumCover } from "../album-cover";
import { AlbumCard, GroupCard } from "../cards";
import {
  Badge,
  Card,
  CardGridSkeleton,
  EmptyState,
  ErrorState,
  SectionHeader,
  Skeleton,
} from "../ui";

const LATEST = { sort_by: "release_date", order: "desc", limit: 12 } as const;

/** Hero artwork: real covers of the most recent releases (none are substituted). */
export function HeroArtwork() {
  const albums = useApi("home-latest", (signal) => api.listAlbums(LATEST, signal));
  const covers = (albums.data?.items ?? []).filter((a) => a.cover_image_url).slice(0, 6);
  if (albums.status === "error") return null;
  return (
    <ul className="grid grid-cols-3 gap-3" aria-label="Artwork rilisan terbaru">
      {albums.data
        ? covers.map((a, i) => (
            <li key={a.id} className={i % 2 ? "translate-y-4" : undefined}>
              <Link href={`/albums/${a.id}`} className="block rounded-2xl">
                <AlbumCover
                  src={a.cover_image_url}
                  title={`${a.title} — ${a.artist.name}`}
                  size="fill"
                />
              </Link>
            </li>
          ))
        : Array.from({ length: 6 }, (_, i) => (
            <li key={i} className={i % 2 ? "translate-y-4" : undefined}>
              <Skeleton className="aspect-square w-full rounded-2xl bg-white/10" />
            </li>
          ))}
    </ul>
  );
}

export function LatestReleases() {
  const albums = useApi("home-latest", (signal) => api.listAlbums(LATEST, signal));
  return (
    <section>
      <SectionHeader title="Rilisan Terbaru" href="/albums">
        Album dan EP terbaru dari seluruh grup di katalog.
      </SectionHeader>
      {albums.status === "error" ? (
        <ErrorState message={albums.error.message} onRetry={albums.reload} />
      ) : !albums.data ? (
        <CardGridSkeleton count={6} label="Memuat rilisan terbaru" />
      ) : albums.data.items.length === 0 ? (
        <EmptyState title="Belum ada album">
          Jalankan <code>kpop ingest albums</code> di backend untuk mengisi katalog.
        </EmptyState>
      ) : (
        <ul className="grid grid-cols-2 gap-x-4 gap-y-6 sm:grid-cols-3 lg:grid-cols-6">
          {albums.data.items.slice(0, 6).map((a) => (
            <li key={a.id}>
              <AlbumCard album={a} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function NewestGroups() {
  const groups = useApi("home-groups", (signal) =>
    api.listGroups({ sort_by: "debut_year", order: "desc", limit: 4, has_albums: true }, signal),
  );
  return (
    <section>
      <SectionHeader title="Grup Debut Terbaru" href="/groups">
        Grup generasi terbaru yang sudah memiliki album di katalog.
      </SectionHeader>
      {groups.status === "error" ? (
        <ErrorState message={groups.error.message} onRetry={groups.reload} />
      ) : !groups.data ? (
        <CardGridSkeleton count={4} label="Memuat grup" />
      ) : groups.data.items.length === 0 ? (
        <EmptyState title="Katalog grup masih kosong">
          Jalankan <code>kpop ingest catalog</code> di backend.
        </EmptyState>
      ) : (
        <ul className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {groups.data.items.map((g) => (
            <li key={g.id}>
              <GroupCard group={g} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** Chart teaser: shows real ranking rows, or the real reason why there are none. */
export function TopAlbumsTeaser() {
  const ranking = useApi("home-ranking", (signal) => api.monthlyRanking({ limit: 5 }, signal));
  const data = ranking.data;
  return (
    <Card className="h-full p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-2xl tracking-wide text-ink">Top Albums Bulan Ini</h2>
        {data ? <Badge tone="brand">{formatMonth(data.period_month)}</Badge> : null}
      </div>
      <p className="mt-1 text-sm text-slate-600">
        Digital Popularity / Engagement Ranking (50% Spotify, 50% YouTube) — bukan penjualan fisik.
      </p>
      {ranking.status === "error" ? (
        <div className="mt-4">
          <ErrorState message={ranking.error.message} onRetry={ranking.reload} />
        </div>
      ) : !data ? (
        <div className="mt-4 space-y-3">
          {Array.from({ length: 3 }, (_, i) => (
            <Skeleton key={i} className="h-12 w-full" />
          ))}
        </div>
      ) : data.main_ranking.items.length > 0 ? (
        <ol className="mt-4 space-y-2">
          {data.main_ranking.items.map((item) => (
            <li key={item.album.id} className="flex items-center gap-3">
              <span className="w-8 text-center font-display text-2xl text-brand-700">
                {item.rank_position}
              </span>
              <AlbumCover src={item.album.cover_image_url} title={item.album.title} size="sm" />
              <div className="min-w-0 flex-1">
                <p className="truncate font-semibold text-ink">{item.album.title}</p>
                <p className="truncate text-sm text-slate-600">{item.album.artist.name}</p>
              </div>
              <span className="tabular-nums text-sm text-slate-700">
                {formatScore(item.composite_score)}
              </span>
            </li>
          ))}
        </ol>
      ) : (
        <div className="mt-4 rounded-2xl bg-brand-50 p-4 text-sm text-brand-900">
          <p className="font-semibold">Belum ada album di ranking bulan ini</p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {data.availability.notes.map((n) => (
              <li key={n}>{n}</li>
            ))}
          </ul>
          <p className="mt-2 text-xs">
            Karena itu bagian &quot;trending&quot; dan &quot;artis populer&quot; juga belum
            ditampilkan: tidak ada sinyal popularitas yang valid untuk diurutkan.
          </p>
        </div>
      )}
      <Link
        href="/rankings"
        className="mt-4 inline-flex rounded-full px-3 py-2 text-sm font-semibold text-brand-700 hover:bg-brand-50"
      >
        Buka chart lengkap <span aria-hidden>&nbsp;→</span>
      </Link>
    </Card>
  );
}
