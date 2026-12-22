import type { ReactNode } from "react";

import {
  formatDate,
  formatDateTime,
  formatDuration,
  formatNumber,
  RELEASE_TYPE_LABEL,
} from "@/lib/format";
import type { AlbumComparisonItem, CompareResponse } from "@/lib/types";

import { AlbumCover, Badge, Card, DataStatusBadge, Missing, Notice, ScoreBar, Value } from "../ui";

function Row({ label, children, hint }: { label: string; children: ReactNode[]; hint?: string }) {
  return (
    <tr className="border-t border-slate-100 align-top">
      <th
        scope="row"
        className="sticky left-0 z-10 w-40 bg-white px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-slate-500"
      >
        {label}
        {hint ? (
          <span className="mt-0.5 block normal-case tracking-normal text-slate-400">{hint}</span>
        ) : null}
      </th>
      {children.map((cell, i) => (
        <td key={i} className="min-w-48 px-4 py-3 text-sm text-slate-800">
          {cell}
        </td>
      ))}
    </tr>
  );
}

function maxOf(values: (number | null)[]): number | null {
  const present = values.filter((v): v is number => v !== null);
  return present.length >= 2 ? Math.max(...present) : null;
}

function PopularityChart({ albums }: { albums: AlbumComparisonItem[] }) {
  const anyValue = albums.some((a) => a.spotify_metrics.popularity !== null);
  return (
    <Card className="p-4 sm:p-5">
      <h3 className="font-display text-lg tracking-wide text-ink">Spotify popularity (0–100)</h3>
      <p className="mt-1 text-xs text-slate-500">
        Indikator algoritmik Spotify — bukan jumlah stream aktual.
      </p>
      {anyValue ? (
        <ul className="mt-4 space-y-3" aria-label="Grafik Spotify popularity">
          {albums.map((a) => (
            <li
              key={a.id}
              className="grid grid-cols-1 gap-1 sm:grid-cols-[12rem_1fr] sm:items-center sm:gap-3"
            >
              <span className="truncate text-sm text-slate-700">{a.title}</span>
              <ScoreBar value={a.spotify_metrics.popularity} label={`Popularity ${a.title}`} />
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-4 text-sm text-slate-500">
          Tidak ada album terpilih yang memiliki skor popularity Spotify. Data tidak diganti dengan
          0.
        </p>
      )}
    </Card>
  );
}

/** Track count is catalog metadata (MusicBrainz), so it is comparable even without platform data. */
function TrackCountChart({ albums }: { albums: AlbumComparisonItem[] }) {
  const max = Math.max(0, ...albums.map((a) => a.track_count ?? 0));
  return (
    <Card className="p-4 sm:p-5">
      <h3 className="font-display text-lg tracking-wide text-ink">Jumlah lagu</h3>
      <p className="mt-1 text-xs text-slate-500">Dari tracklist MusicBrainz.</p>
      <ul className="mt-4 space-y-3" aria-label="Grafik jumlah lagu">
        {albums.map((a) => (
          <li
            key={a.id}
            className="grid grid-cols-1 gap-1 sm:grid-cols-[12rem_1fr] sm:items-center sm:gap-3"
          >
            <span className="truncate text-sm text-slate-700">
              {a.title} <span className="text-slate-500">· {a.artist.name}</span>
            </span>
            <ScoreBar value={a.track_count} max={max || 1} label={`Jumlah lagu ${a.title}`} />
          </li>
        ))}
      </ul>
    </Card>
  );
}

export function ComparisonResult({ data }: { data: CompareResponse }) {
  const { albums } = data;
  const topPopularity = maxOf(albums.map((a) => a.spotify_metrics.popularity));
  const topFollowers = maxOf(albums.map((a) => a.spotify_metrics.artist_followers));
  const youtubeDisabled = albums.every(
    (a) => a.youtube_metrics.integration_status === "DISABLED_PENDING_COMPLIANCE",
  );

  return (
    <div className="space-y-4" aria-label="Hasil perbandingan">
      <div className="grid gap-4 lg:grid-cols-2">
        <TrackCountChart albums={albums} />
        <PopularityChart albums={albums} />
      </div>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto" data-testid="comparison-scroll">
          <table className="w-full border-collapse">
            <caption className="sr-only">Perbandingan {albums.length} album</caption>
            <thead>
              <tr>
                <th
                  scope="col"
                  className="sticky left-0 z-10 w-40 bg-white px-4 py-4 text-left text-xs text-slate-400"
                >
                  Album
                </th>
                {albums.map((a) => (
                  <th key={a.id} scope="col" className="min-w-48 px-4 py-4 text-left align-top">
                    <AlbumCover src={a.cover_image_url} title={a.title} size="lg" />
                    <p className="mt-3 text-base font-semibold leading-snug text-slate-900">
                      {a.title}
                    </p>
                    {a.title_disambiguation ? (
                      <p className="text-xs font-normal text-slate-500">{a.title_disambiguation}</p>
                    ) : null}
                    <p className="text-sm font-normal text-slate-500">{a.artist.name}</p>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <Row label="Tanggal rilis">
                {albums.map((a) => (
                  <Value key={a.id} value={formatDate(a.release_date)} />
                ))}
              </Row>
              <Row label="Tipe rilis">
                {albums.map((a) => (
                  <Value
                    key={a.id}
                    value={
                      a.release_type ? (RELEASE_TYPE_LABEL[a.release_type] ?? a.release_type) : null
                    }
                  />
                ))}
              </Row>
              <Row label="Jumlah lagu">
                {albums.map((a) => (
                  <Value key={a.id} value={formatNumber(a.track_count)} />
                ))}
              </Row>
              <Row label="Total durasi" hint="MusicBrainz, hanya bila semua lagu diketahui">
                {albums.map((a) => (
                  <Value key={a.id} value={formatDuration(a.total_duration_ms)} />
                ))}
              </Row>
              <Row label="Spotify popularity" hint="0–100, bukan stream">
                {albums.map((a) => (
                  <div key={a.id} className="space-y-1">
                    <ScoreBar
                      value={a.spotify_metrics.popularity}
                      label={`Popularity ${a.title}`}
                    />
                    {topPopularity !== null && a.spotify_metrics.popularity === topPopularity ? (
                      <Badge tone="brand">Tertinggi</Badge>
                    ) : null}
                  </div>
                ))}
              </Row>
              <Row label="Followers artis" hint="Spotify">
                {albums.map((a) => (
                  <div key={a.id} className="space-y-1">
                    <Value value={formatNumber(a.spotify_metrics.artist_followers)} />
                    {topFollowers !== null &&
                    a.spotify_metrics.artist_followers === topFollowers ? (
                      <div>
                        <Badge tone="brand">Tertinggi</Badge>
                      </div>
                    ) : null}
                  </div>
                ))}
              </Row>
              <Row label="Status data Spotify">
                {albums.map((a) => (
                  <div key={a.id} className="space-y-1">
                    <DataStatusBadge status={a.spotify_metrics.data_status} />
                    <p className="text-xs text-slate-500">
                      Diperbarui: {formatDateTime(a.spotify_metrics.last_updated_at) ?? <Missing />}
                    </p>
                  </div>
                ))}
              </Row>
              <Row label="YouTube" hint="views, likes, comments">
                {albums.map((a) =>
                  a.youtube_metrics.integration_status === "DISABLED_PENDING_COMPLIANCE" ? (
                    <div key={a.id} className="space-y-1">
                      <Badge tone="muted">Integrasi dinonaktifkan</Badge>
                      <Missing />
                    </div>
                  ) : (
                    <dl key={a.id} className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
                      <dt className="text-slate-500">Views</dt>
                      <dd>
                        <Value value={formatNumber(a.youtube_metrics.view_count)} />
                      </dd>
                      <dt className="text-slate-500">Likes</dt>
                      <dd>
                        <Value value={formatNumber(a.youtube_metrics.like_count)} />
                      </dd>
                      <dt className="text-slate-500">Comments</dt>
                      <dd>
                        <Value value={formatNumber(a.youtube_metrics.comment_count)} />
                      </dd>
                      <dt className="text-slate-500">Status</dt>
                      <dd>
                        <DataStatusBadge status={a.youtube_metrics.data_status} />
                      </dd>
                    </dl>
                  ),
                )}
              </Row>
              <Row label="Sumber metadata">
                {albums.map((a) => (
                  <div key={a.id} className="space-y-1 text-xs text-slate-500">
                    <p>
                      MusicBrainz
                      {a.source_ids.musicbrainz_release_group_id ? "" : " (belum dipetakan)"}
                    </p>
                    <p>Spotify{a.source_ids.spotify_album_id ? "" : " (belum dipetakan)"}</p>
                    <p>Diperbarui: {formatDateTime(a.metadata_last_updated_at)}</p>
                  </div>
                ))}
              </Row>
            </tbody>
          </table>
        </div>
      </Card>

      <div className="grid gap-3 md:grid-cols-2">
        <Notice title="Tentang metrik Spotify">
          <p>{albums[0]?.spotify_metrics.disclaimer}</p>
        </Notice>
        <Notice title="Tentang metrik YouTube" tone={youtubeDisabled ? "warning" : "info"}>
          {youtubeDisabled ? <p>{albums[0]?.youtube_metrics.note}</p> : null}
          <p>{albums[0]?.youtube_metrics.disclaimer}</p>
        </Notice>
      </div>
      <p className="text-xs text-slate-400">Dibuat: {formatDateTime(data.generated_at)}</p>
    </div>
  );
}
