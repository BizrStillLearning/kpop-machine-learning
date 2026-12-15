import Link from "next/link";

import {
  formatDate,
  GENERATION_LABEL,
  GROUP_CATEGORY_LABEL,
  GROUP_STATUS_LABEL,
  RELEASE_TYPE_LABEL,
} from "@/lib/format";
import type { AlbumSummary, GroupSummary } from "@/lib/types";

import { AlbumCover } from "./album-cover";
import { Badge } from "./ui";

export function releaseTypeLabel(type: string | null): string {
  return (type && RELEASE_TYPE_LABEL[type]) ?? type ?? "Tipe tidak diketahui";
}

/** Album tile: artwork first. Cover and title open the album; the artist name opens the group. */
export function AlbumCard({ album }: { album: AlbumSummary }) {
  const href = `/albums/${album.id}`;
  const isGroup = album.artist.artist_type === "group";
  return (
    <article className="group/card space-y-2.5">
      <Link
        href={href}
        tabIndex={-1}
        aria-hidden
        className="block transition-transform duration-200 group-hover/card:-translate-y-1"
      >
        <AlbumCover src={album.cover_image_url} title={album.title} size="fill" />
      </Link>
      <div className="min-w-0">
        <h3 className="line-clamp-2 text-base font-semibold leading-snug text-ink">
          <Link href={href} className="hover:text-brand-700">
            {album.title}
          </Link>
        </h3>
        {album.title_disambiguation ? (
          <p className="truncate text-xs text-slate-500">{album.title_disambiguation}</p>
        ) : null}
        <p className="truncate text-sm text-slate-600">
          {isGroup ? (
            <Link
              href={`/groups/${album.artist.id}`}
              className="underline-offset-2 hover:text-brand-700 hover:underline"
            >
              {album.artist.name}
            </Link>
          ) : (
            album.artist.name
          )}
        </p>
        <p className="mt-0.5 text-xs text-slate-500">
          {releaseTypeLabel(album.release_type)}
          {album.release_date ? ` · ${formatDate(album.release_date)}` : ""}
          {album.track_count !== null ? ` · ${album.track_count} lagu` : ""}
        </p>
      </div>
    </article>
  );
}

/** Group profile card. The cover is the group's own latest album artwork (or Spotify image). */
export function GroupCard({ group }: { group: GroupSummary }) {
  const cover = group.image_url ?? group.latest_album_cover_url ?? null;
  return (
    <Link
      href={`/groups/${group.id}`}
      className="group/card block h-full overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-card transition duration-200 hover:-translate-y-1 hover:shadow-lift"
    >
      <div className="relative">
        <AlbumCover src={cover} title={`${group.name} (artwork album terbaru)`} size="fill" />
        <div
          aria-hidden
          className="pointer-events-none absolute inset-x-0 bottom-0 h-1/2 rounded-b-2xl bg-gradient-to-t from-ink/80 to-transparent"
        />
        <p className="absolute inset-x-3 bottom-2.5 truncate font-display text-lg tracking-wide text-white">
          {group.name}
        </p>
      </div>
      <div className="space-y-2 p-3">
        <p className="truncate text-sm text-slate-600">
          {group.debut_year ? `Debut ${group.debut_year}` : "Tahun debut tidak tersedia"}
          {group.current_labels.length ? ` · Label: ${group.current_labels.join(", ")}` : ""}
        </p>
        <div className="flex flex-wrap gap-1">
          {group.generation ? (
            <Badge tone="brand">{GENERATION_LABEL[group.generation]}</Badge>
          ) : null}
          {group.group_category ? (
            <Badge tone="accent">{GROUP_CATEGORY_LABEL[group.group_category]}</Badge>
          ) : (
            <Badge tone="muted">Tipe tidak diketahui</Badge>
          )}
          {group.status !== "no_end_recorded" ? (
            <Badge tone="muted">{GROUP_STATUS_LABEL[group.status]}</Badge>
          ) : null}
        </div>
      </div>
    </Link>
  );
}
