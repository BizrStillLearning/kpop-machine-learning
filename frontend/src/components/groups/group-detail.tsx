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
import type {
  AlbumSummary,
  GroupDetail,
  GroupYouTubeResponse,
  LabelRelation,
  Paginated,
} from "@/lib/types";
import { type AsyncState, useApi } from "@/lib/use-api";

import { AlbumCard } from "../cards";

import {
  AlbumCover,
  Badge,
  Card,
  CardGridSkeleton,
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

type AlbumsState = AsyncState<Paginated<AlbumSummary>> & { reload: () => void };

export function GroupDetailView({ id }: { id: string }) {
  const group = useApi(`group:${id}`, (signal) => api.getGroup(id, signal));
  const albums = useApi(`group-albums:${id}`, (signal) =>
    api.listAlbums({ artist_id: id, limit: 100, sort_by: "release_date" }, signal),
  );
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
      <GroupHero
        g={g}
        cover={g.image_url ?? albums.data?.items.find((a) => a.cover_image_url)?.cover_image_url}
      />
      <AlbumsCard groupId={g.id} groupName={g.name} albums={albums} />
      <div className="grid gap-6 lg:grid-cols-2">
        <MembersCard g={g} />
        <LabelsCard g={g} />
        <LinksCard g={g} />
      </div>
      <YouTubeCard groupId={g.id} />
    </div>
  );
}

function PlatformLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex min-h-11 items-center rounded-full bg-white/10 px-4 py-2 text-sm font-semibold text-white ring-1 ring-white/25 transition-colors hover:bg-white/20"
    >
      {children}
      <span className="sr-only"> (membuka tab baru)</span>
    </a>
  );
}

function GroupHero({ g, cover }: { g: GroupDetail; cover: string | null | undefined }) {
  const current = g.members.filter((m) => m.membership_status === "current").length;
  const stats: [string, React.ReactNode][] = [
    ["Debut", formatDate(g.debut_date) ?? g.debut_year ?? <Missing />],
    ["Label rekaman saat ini", g.current_labels.length ? g.current_labels.join(", ") : <Missing />],
    ["Member aktif", g.members.length ? current : <Missing />],
    ["Album & EP", g.album_count],
  ];
  return (
    <header className="relative overflow-hidden rounded-3xl bg-ink text-white shadow-lift">
      <div
        aria-hidden
        className="absolute inset-0 bg-[radial-gradient(circle_at_15%_20%,rgb(108_59_206/0.55),transparent_55%),radial-gradient(circle_at_85%_90%,rgb(255_46_136/0.3),transparent_50%)]"
      />
      <div className="relative grid gap-6 p-6 sm:p-8 md:grid-cols-[auto_1fr] md:items-center">
        <div className="w-40 sm:w-48">
          <AlbumCover src={cover ?? null} title={`${g.name} (artwork album terbaru)`} size="fill" />
        </div>
        <div className="min-w-0 space-y-3">
          <div className="flex flex-wrap gap-1.5">
            {g.generation ? <Badge tone="brand">{GENERATION_LABEL[g.generation]}</Badge> : null}
            {g.group_category ? (
              <Badge tone="accent">{GROUP_CATEGORY_LABEL[g.group_category]}</Badge>
            ) : (
              <Badge tone="muted">Tipe tidak diketahui</Badge>
            )}
            <Badge tone="muted">{GROUP_STATUS_LABEL[g.status]}</Badge>
          </div>
          <h1 className="font-display text-4xl tracking-wide sm:text-5xl">{g.name}</h1>
          {g.aliases.length ? (
            <p className="text-sm text-brand-200">Nama lain: {g.aliases.join(", ")}</p>
          ) : null}
          {g.disambiguation ? <p className="text-sm text-slate-300">{g.disambiguation}</p> : null}
          <dl className="grid grid-cols-2 gap-3 pt-1 sm:grid-cols-4">
            {stats.map(([label, value]) => (
              <div key={label} className="rounded-2xl bg-white/5 px-3 py-2 ring-1 ring-white/10">
                <dt className="text-xs text-slate-300">{label}</dt>
                <dd className="mt-0.5 truncate font-semibold text-white [&_span]:text-slate-300">
                  {value}
                </dd>
              </div>
            ))}
          </dl>
          <div className="flex flex-wrap gap-2 pt-1">
            {g.spotify ? <PlatformLink href={g.spotify.url}>Spotify</PlatformLink> : null}
            {g.youtube ? <PlatformLink href={g.youtube.url}>YouTube</PlatformLink> : null}
            {g.sources.official_url ? (
              <PlatformLink href={g.sources.official_url}>Situs resmi</PlatformLink>
            ) : null}
            {g.sources.musicbrainz_url ? (
              <PlatformLink href={g.sources.musicbrainz_url}>MusicBrainz</PlatformLink>
            ) : null}
          </div>
          <p className="text-xs text-slate-400">{g.generation_note}</p>
          <p className="text-xs text-slate-400">{g.metadata_note}</p>
        </div>
      </div>
    </header>
  );
}

function MembersCard({ g }: { g: GroupDetail }) {
  const current = g.members.filter((m) => m.membership_status === "current");
  const former = g.members.filter((m) => m.membership_status === "former");
  return (
    <Card className="p-5">
      <h2 className="font-display text-xl tracking-wide text-ink">Member</h2>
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

function LabelsCard({ g }: { g: GroupDetail }) {
  const current = g.label_relations.filter((r) => r.relation_status === "current");
  const former = g.label_relations.filter((r) => r.relation_status === "former");
  const row = (r: LabelRelation) => (
    <li key={`${r.musicbrainz_label_id}-${r.relation_type}-${r.begin}`}>
      <ExternalLink href={r.musicbrainz_url}>{r.name}</ExternalLink>
      <span className="text-slate-500">
        {" "}
        · {r.relation_type}
        {r.begin || r.end ? ` · ${[r.begin, r.end].filter(Boolean).join(" – ")}` : ""}
      </span>
    </li>
  );
  return (
    <Card className="p-5 text-sm">
      <h2 className="font-display text-xl tracking-wide text-ink">Label</h2>
      <p className="mt-1 text-xs text-slate-500">
        Relasi label menurut MusicBrainz (belum diverifikasi ke situs resmi agensi). Label rekaman
        atau distributor belum tentu agensi manajemen grup, dan label member solo tidak dicampur.
      </p>
      {g.label_relations.length === 0 ? (
        <p className="mt-3">
          <Missing label="Belum ada relasi label di MusicBrainz" />
        </p>
      ) : (
        <>
          <h3 className="mt-3 font-medium text-slate-700">Saat ini</h3>
          {current.length ? (
            <ul className="mt-1 space-y-1">{current.map(row)}</ul>
          ) : (
            <p className="mt-1">
              <Missing label="Tidak ada relasi aktif" />
            </p>
          )}
          {former.length ? (
            <>
              <h3 className="mt-3 font-medium text-slate-700">Sebelumnya</h3>
              <ul className="mt-1 space-y-1 text-slate-600">{former.map(row)}</ul>
            </>
          ) : null}
        </>
      )}
    </Card>
  );
}

function LinksCard({ g }: { g: GroupDetail }) {
  return (
    <Card className="space-y-3 p-5 text-sm">
      <h2 className="font-display text-xl tracking-wide text-ink">Tautan & sumber</h2>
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

function AlbumsCard({
  groupId,
  groupName,
  albums,
}: {
  groupId: string;
  groupName: string;
  albums: AlbumsState;
}) {
  return (
    <section aria-labelledby="group-albums">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
        <div>
          <h2 id="group-albums" className="font-display text-2xl tracking-wide text-ink">
            Diskografi{albums.data ? ` (${albums.data.total_items})` : ""}
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Hanya rilisan dengan grup ini sebagai artis utama (album solo member tidak dicampur).
          </p>
        </div>
        <Link
          href={`/albums?artist_id=${groupId}&artist_name=${encodeURIComponent(groupName)}`}
          className="rounded-full px-3 py-2 text-sm font-semibold text-brand-700 hover:bg-brand-50"
        >
          Buka di Katalog Album <span aria-hidden>→</span>
        </Link>
      </div>
      {albums.status === "error" ? (
        <ErrorState message={albums.error.message} onRetry={albums.reload} />
      ) : !albums.data ? (
        <CardGridSkeleton count={5} label="Memuat album" />
      ) : albums.data.items.length === 0 ? (
        <EmptyState title="Belum ada album">
          MusicBrainz belum memiliki album/EP resmi untuk grup ini, atau album belum di-ingest (
          <code>kpop ingest albums</code>).
        </EmptyState>
      ) : (
        <ul className="grid grid-cols-2 gap-x-4 gap-y-6 sm:grid-cols-3 lg:grid-cols-5">
          {albums.data.items.map((a) => (
            <li key={a.id}>
              <AlbumCard album={a} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function YouTubeCard({ groupId }: { groupId: string }) {
  const yt = useApi(`group-youtube:${groupId}`, (signal) => api.groupYouTube(groupId, signal));
  return (
    <Card className="p-5">
      <h2 className="font-display text-xl tracking-wide text-ink">Video YouTube</h2>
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
