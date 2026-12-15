"use client";

import Link from "next/link";

import { api } from "@/lib/api";
import { formatDate, formatDateTime } from "@/lib/format";
import type { AlbumDetail } from "@/lib/types";
import { useApi } from "@/lib/use-api";

import { releaseTypeLabel } from "../cards";
import {
  AlbumCover,
  Badge,
  ButtonLink,
  Card,
  DataStatusBadge,
  ErrorState,
  LoadingRows,
  Missing,
  Notice,
  ScoreBar,
} from "../ui";

function duration(ms: number | null): string | null {
  if (ms === null) return null;
  const s = Math.round(ms / 1000);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export function AlbumDetailView({ id }: { id: string }) {
  const album = useApi(`album:${id}`, (signal) => api.getAlbum(id, signal));
  if (album.status === "error") {
    return (
      <ErrorState
        title={album.error.status === 404 ? "Album tidak ditemukan" : undefined}
        message={album.error.message}
        onRetry={album.error.status === 404 ? undefined : album.reload}
      />
    );
  }
  if (!album.data) return <LoadingRows rows={4} label="Memuat detail album" />;
  const a = album.data;
  return (
    <div className="space-y-8">
      <AlbumHero a={a} />
      <div className="grid gap-6 lg:grid-cols-[1.6fr_1fr]">
        <Tracklist a={a} />
        <div className="space-y-6">
          <MetricsCard a={a} />
          <Card className="p-5 text-sm">
            <h2 className="font-display text-xl tracking-wide text-ink">Video terkait</h2>
            <div className="mt-3">
              <Notice tone="warning" title="Video YouTube belum ditampilkan">
                <p>
                  Data YouTube menunggu tinjauan kepatuhan YouTube API Services (PENDING), jadi
                  video tidak diambil maupun ditampilkan.
                </p>
              </Notice>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}

function AlbumHero({ a }: { a: AlbumDetail }) {
  const spotify = a.source_ids.spotify_album_id;
  const mbGroup = a.source_ids.musicbrainz_release_group_id;
  return (
    <header className="relative overflow-hidden rounded-3xl bg-ink text-white shadow-lift">
      <div
        aria-hidden
        className="absolute inset-0 bg-[radial-gradient(circle_at_20%_15%,rgb(108_59_206/0.55),transparent_55%),radial-gradient(circle_at_90%_85%,rgb(255_46_136/0.28),transparent_50%)]"
      />
      <div className="relative grid gap-6 p-6 sm:p-8 md:grid-cols-[minmax(0,20rem)_1fr] md:items-end">
        <AlbumCover src={a.cover_image_url} title={a.title} size="xl" />
        <div className="min-w-0 space-y-3">
          <Badge tone="accent">{releaseTypeLabel(a.release_type)}</Badge>
          <h1 className="font-display text-4xl leading-tight tracking-wide sm:text-5xl">
            {a.title}
          </h1>
          {a.title_disambiguation ? (
            <p className="text-sm text-slate-300">
              {a.title_disambiguation} · keterangan pembeda dari MusicBrainz, bukan bagian judul
            </p>
          ) : null}
          <p className="text-lg text-brand-200">
            {a.artist.artist_type === "group" ? (
              <Link href={`/groups/${a.artist.id}`} className="hover:text-white hover:underline">
                {a.artist.name}
              </Link>
            ) : (
              a.artist.name
            )}
          </p>
          <p className="text-sm text-slate-300">
            {formatDate(a.release_date) ?? "Tanggal rilis tidak tersedia"}
            {a.track_count !== null ? ` · ${a.track_count} lagu` : ""}
          </p>
          <div className="flex flex-wrap gap-2 pt-2">
            <ButtonLink href={`/compare?ids=${a.id}`} variant="secondary">
              Bandingkan album ini
            </ButtonLink>
            {spotify ? (
              <a
                href={`https://open.spotify.com/album/${spotify}`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-11 items-center rounded-full px-5 py-2.5 text-sm font-semibold text-white ring-1 ring-white/40 hover:bg-white/10"
              >
                Buka di Spotify<span className="sr-only"> (membuka tab baru)</span>
              </a>
            ) : null}
            {mbGroup ? (
              <a
                href={`https://musicbrainz.org/release-group/${mbGroup}`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-11 items-center rounded-full px-5 py-2.5 text-sm font-semibold text-white ring-1 ring-white/40 hover:bg-white/10"
              >
                MusicBrainz<span className="sr-only"> (membuka tab baru)</span>
              </a>
            ) : null}
          </div>
        </div>
      </div>
    </header>
  );
}

function Tracklist({ a }: { a: AlbumDetail }) {
  return (
    <Card className="p-5">
      <h2 className="font-display text-xl tracking-wide text-ink">Tracklist</h2>
      {a.songs.length === 0 ? (
        <p className="mt-3 text-sm">
          <Missing label="Tracklist belum tersedia dari sumber" />
        </p>
      ) : (
        <ol className="mt-3 divide-y divide-slate-100">
          {a.songs.map((s) => (
            <li key={s.id} className="flex items-center gap-3 py-2.5 text-sm">
              <span className="w-6 text-right tabular-nums text-slate-500">{s.track_number}</span>
              <span className="min-w-0 flex-1 truncate font-medium text-ink">{s.title}</span>
              {s.is_title_track ? <Badge tone="accent">Title track</Badge> : null}
              <span className="tabular-nums text-slate-500">{duration(s.duration_ms) ?? ""}</span>
            </li>
          ))}
        </ol>
      )}
      <p className="mt-3 text-xs text-slate-500">
        Sumber: MusicBrainz · diperbarui {formatDateTime(a.metadata_last_updated_at)}
      </p>
    </Card>
  );
}

function MetricsCard({ a }: { a: AlbumDetail }) {
  const sp = a.spotify_metrics;
  return (
    <Card className="space-y-4 p-5 text-sm">
      <h2 className="font-display text-xl tracking-wide text-ink">Metrik platform</h2>
      <div className="space-y-1.5">
        <div className="flex items-center justify-between gap-2">
          <span className="font-medium text-slate-700">Spotify popularity</span>
          <DataStatusBadge status={sp.data_status} />
        </div>
        <ScoreBar value={sp.popularity} label={`Spotify popularity ${a.title}`} />
        <p className="text-xs text-slate-500">{sp.disclaimer}</p>
      </div>
      <div className="space-y-1.5 border-t border-slate-100 pt-4">
        <div className="flex items-center justify-between gap-2">
          <span className="font-medium text-slate-700">YouTube</span>
          <DataStatusBadge status={a.youtube_metrics.data_status} />
        </div>
        <p className="text-xs text-slate-500">
          {a.youtube_metrics.note ?? a.youtube_metrics.disclaimer}
        </p>
      </div>
    </Card>
  );
}
