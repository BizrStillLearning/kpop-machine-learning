"use client";

import Link from "next/link";

import { api } from "@/lib/api";
import {
  formatDate,
  formatDateTime,
  formatNumber,
  GENERATION_LABEL,
  GROUP_CATEGORY_LABEL,
  GROUP_STATUS_LABEL,
} from "@/lib/format";
import type { GroupDetail, GroupYouTubeResponse } from "@/lib/types";
import { useApi } from "@/lib/use-api";

import { AlbumCard } from "../albums/albums-catalog";

import {
  AlbumCover,
  Badge,
  Card,
  EmptyState,
  ErrorState,
  LoadingRows,
  Missing,
  Notice,
} from "../ui";

const YOUTUBE_STATUS_TEXT: Record<GroupYouTubeResponse["status"], string> = {
  DISABLED_PENDING_COMPLIANCE:
    "Data video YouTube belum ditampilkan: tinjauan kepatuhan YouTube API Services masih PENDING.",
  NOT_CONFIGURED: "YOUTUBE_API_KEY belum dikonfigurasi di backend.",
  NO_CHANNEL: "Channel YouTube resmi belum tertaut di MusicBrainz.",
  CHANNEL_NOT_FOUND: "Channel yang tertaut tidak ditemukan di YouTube.",
  QUOTA_EXCEEDED: "Kuota harian YouTube Data API habis. Coba lagi setelah kuota direset.",
  UNAVAILABLE: "Data YouTube sementara tidak dapat diambil.",
  OK: "",
};

function ExternalLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="font-medium text-brand-700 underline-offset-2 hover:underline"
    >
      {children}
    </a>
  );
}

export function GroupDetailView({ id }: { id: string }) {
  const group = useApi(`group:${id}`, (signal) => api.getGroup(id, signal));
  if (group.status === "error") {
    return (
      <ErrorState
        title={group.error.status === 404 ? "Grup tidak ditemukan" : undefined}
        message={group.error.message}
        onRetry={group.error.status === 404 ? undefined : group.reload}
      />
    );
  }
  if (!group.data) return <LoadingRows rows={4} label="Memuat detail grup" />;
  const g = group.data;
  return (
    <div className="space-y-6">
      <GroupHeader g={g} />
      <div className="grid gap-6 lg:grid-cols-2">
        <MembersCard g={g} />
        <LinksCard g={g} />
      </div>
      <AlbumsCard groupId={g.id} groupName={g.name} />
      <YouTubeCard groupId={g.id} />
    </div>
  );
}

function GroupHeader({ g }: { g: GroupDetail }) {
  return (
    <header className="flex flex-wrap items-start gap-4">
      <AlbumCover src={g.image_url} title={g.name} size="lg" />
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{g.name}</h1>
        {g.aliases.length ? (
          <p className="text-sm text-slate-600">Nama lain: {g.aliases.join(", ")}</p>
        ) : null}
        <div className="flex flex-wrap gap-1">
          {g.generation ? <Badge tone="brand">{GENERATION_LABEL[g.generation]}</Badge> : null}
          {g.group_category ? (
            <Badge>{GROUP_CATEGORY_LABEL[g.group_category]}</Badge>
          ) : (
            <Badge tone="muted">Tipe belum terverifikasi</Badge>
          )}
          <Badge tone={g.status === "active" ? "success" : "muted"}>
            {GROUP_STATUS_LABEL[g.status]}
          </Badge>
        </div>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          <dt className="text-slate-500">Debut</dt>
          <dd>{formatDate(g.debut_date) ?? g.debut_year ?? <Missing />}</dd>
          <dt className="text-slate-500">Label / agensi</dt>
          <dd>{g.agency_name ?? <Missing />}</dd>
          <dt className="text-slate-500">Negara</dt>
          <dd>{g.country ?? <Missing />}</dd>
          {g.disambiguation ? (
            <>
              <dt className="text-slate-500">Deskripsi</dt>
              <dd>{g.disambiguation}</dd>
            </>
          ) : null}
        </dl>
        <p className="text-xs text-slate-500">{g.generation_note}</p>
      </div>
    </header>
  );
}

function MembersCard({ g }: { g: GroupDetail }) {
  const current = g.members.filter((m) => m.membership_status === "current");
  const former = g.members.filter((m) => m.membership_status === "former");
  return (
    <Card className="p-4">
      <h2 className="font-semibold text-slate-900">Member</h2>
      <p className="mt-1 text-xs text-slate-500">
        Nama sesuai MusicBrainz (umumnya nama panggung). Posisi dan nama asli tidak ditampilkan
        karena belum tersedia dari sumber terverifikasi.
      </p>
      {g.members.length === 0 ? (
        <p className="mt-3 text-sm">
          <Missing label="Data member belum tersedia di MusicBrainz" />
        </p>
      ) : (
        <>
          <ul className="mt-3 space-y-1 text-sm">
            {current.map((m) => (
              <li key={`${m.artist_id}-${m.begin}`} className="flex justify-between gap-2">
                <span>{m.name}</span>
                <span className="text-slate-500">{m.begin ? `sejak ${m.begin}` : ""}</span>
              </li>
            ))}
          </ul>
          {former.length ? (
            <>
              <h3 className="mt-4 text-sm font-medium text-slate-700">Mantan member</h3>
              <ul className="mt-1 space-y-1 text-sm text-slate-600">
                {former.map((m) => (
                  <li key={`${m.artist_id}-${m.begin}`} className="flex justify-between gap-2">
                    <span>{m.name}</span>
                    <span className="text-slate-500">
                      {[m.begin, m.end].filter(Boolean).join(" – ")}
                    </span>
                  </li>
                ))}
              </ul>
            </>
          ) : null}
        </>
      )}
    </Card>
  );
}

function LinksCard({ g }: { g: GroupDetail }) {
  return (
    <Card className="space-y-3 p-4 text-sm">
      <h2 className="font-semibold text-slate-900">Tautan & sumber</h2>
      <div>
        <p className="text-slate-500">Spotify</p>
        {g.spotify ? (
          <ExternalLink href={g.spotify.url}>Buka di Spotify</ExternalLink>
        ) : (
          <Missing label="Belum tertaut ke Spotify" />
        )}
      </div>
      <div>
        <p className="text-slate-500">Channel YouTube</p>
        {g.youtube ? (
          <>
            <ExternalLink href={g.youtube.url}>Buka channel</ExternalLink>
            <p className="text-xs text-slate-500">{g.youtube.note}</p>
          </>
        ) : (
          <Missing label="Belum tertaut" />
        )}
      </div>
      <div>
        <p className="text-slate-500">Situs resmi</p>
        {g.sources.official_url ? (
          <ExternalLink href={g.sources.official_url}>{g.sources.official_url}</ExternalLink>
        ) : (
          <Missing />
        )}
      </div>
      <div>
        <p className="text-slate-500">Sumber katalog</p>
        {g.sources.musicbrainz_url ? (
          <ExternalLink href={g.sources.musicbrainz_url}>MusicBrainz</ExternalLink>
        ) : (
          <Missing />
        )}
      </div>
      <div className="border-t border-slate-100 pt-3 text-xs text-slate-500">
        <p>Sinkron katalog: {formatDateTime(g.sources.catalog_synced_at) ?? "belum pernah"}</p>
        <p>Sinkron Spotify: {formatDateTime(g.spotify?.synced_at) ?? "belum pernah"}</p>
        <p>Terakhir diperbarui: {formatDateTime(g.updated_at)}</p>
      </div>
    </Card>
  );
}

function AlbumsCard({ groupId, groupName }: { groupId: string; groupName: string }) {
  const albums = useApi(`group-albums:${groupId}`, (signal) =>
    api.listAlbums({ artist_id: groupId, limit: 100, sort_by: "release_date" }, signal),
  );
  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-semibold text-slate-900">
          Album{albums.data ? ` (${albums.data.total_items})` : ""}
        </h2>
        <Link
          href={`/albums?artist_id=${groupId}&artist_name=${encodeURIComponent(groupName)}`}
          className="text-sm font-medium text-brand-700 underline-offset-2 hover:underline"
        >
          Buka di Katalog Album
        </Link>
      </div>
      <p className="mt-1 text-xs text-slate-500">
        Hanya rilisan dengan grup ini sebagai artis utama (album solo member tidak dicampur).
      </p>
      {albums.status === "error" ? (
        <ErrorState message={albums.error.message} onRetry={albums.reload} />
      ) : !albums.data ? (
        <LoadingRows rows={3} label="Memuat album" />
      ) : albums.data.items.length === 0 ? (
        <EmptyState title="Belum ada album">
          MusicBrainz belum memiliki album/EP resmi untuk grup ini, atau album belum di-ingest (
          <code>kpop ingest albums</code>).
        </EmptyState>
      ) : (
        <ul className="mt-3 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
          {albums.data.items.map((a) => (
            <li key={a.id}>
              <AlbumCard album={a} />
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function YouTubeCard({ groupId }: { groupId: string }) {
  const yt = useApi(`group-youtube:${groupId}`, (signal) => api.groupYouTube(groupId, signal));
  return (
    <Card className="p-4">
      <h2 className="font-semibold text-slate-900">Video YouTube</h2>
      {yt.status === "error" ? (
        <ErrorState message={yt.error.message} onRetry={yt.reload} />
      ) : !yt.data ? (
        <LoadingRows rows={2} label="Memuat data YouTube" />
      ) : yt.data.status !== "OK" ? (
        <div className="mt-3">
          <Notice tone="warning" title="Data YouTube tidak ditampilkan">
            <p>{YOUTUBE_STATUS_TEXT[yt.data.status]}</p>
          </Notice>
        </div>
      ) : yt.data.videos.length === 0 ? (
        <p className="mt-3 text-sm text-slate-500">Channel belum memiliki video publik.</p>
      ) : (
        <>
          <p className="mt-1 text-xs text-slate-500">
            {yt.data.videos_note} {yt.data.disclaimer} {yt.data.attribution}. Diambil{" "}
            {formatDateTime(yt.data.fetched_at)}.
          </p>
          <ul className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {yt.data.videos.map((v) => (
              <li key={v.video_id} className="text-sm">
                <a href={v.url} target="_blank" rel="noopener noreferrer" className="block">
                  {v.thumbnail_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={v.thumbnail_url}
                      alt=""
                      loading="lazy"
                      className="aspect-video w-full rounded-lg bg-slate-100 object-cover"
                    />
                  ) : null}
                  <p className="mt-1 line-clamp-2 font-medium text-slate-900">
                    {v.title ?? v.video_id}
                  </p>
                </a>
                <p className="text-xs text-slate-500">
                  {formatDate(v.published_at?.slice(0, 10))} ·{" "}
                  {formatNumber(v.view_count) ?? "Views tersembunyi"} views (kumulatif)
                </p>
              </li>
            ))}
          </ul>
        </>
      )}
    </Card>
  );
}
