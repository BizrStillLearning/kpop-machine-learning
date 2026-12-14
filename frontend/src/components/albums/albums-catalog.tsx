"use client";

import Link from "next/link";
import { useState } from "react";

import { api, type ListAlbumsParams } from "@/lib/api";
import { formatDate, RELEASE_TYPE_LABEL } from "@/lib/format";
import type { AlbumSummary } from "@/lib/types";
import { useApi, useDebounced } from "@/lib/use-api";

import { AlbumCover, Badge, Card, EmptyState, ErrorState, LoadingRows } from "../ui";

const PAGE_SIZE = 24;
const FIRST_YEAR = 2012;
const inputClass =
  "mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm placeholder:text-slate-400 focus:border-brand-500 focus:outline-none";

type ReleaseType = NonNullable<ListAlbumsParams["release_type"]>;

export function AlbumsCatalog({
  initialArtistId,
  initialArtistName,
}: {
  initialArtistId?: string;
  initialArtistName?: string;
}) {
  const [search, setSearch] = useState("");
  const [artist, setArtist] = useState("");
  const [artistId, setArtistId] = useState(initialArtistId ?? "");
  const [year, setYear] = useState("");
  const [type, setType] = useState<ReleaseType | "">("");
  const [page, setPage] = useState(1);
  const debouncedSearch = useDebounced(search.trim(), 300);
  const debouncedArtist = useDebounced(artist.trim(), 300);
  const thisYear = new Date().getFullYear();
  const years = Array.from({ length: thisYear - FIRST_YEAR + 1 }, (_, i) => thisYear - i);

  const params: ListAlbumsParams = {
    search: debouncedSearch || undefined,
    artist: debouncedArtist || undefined,
    artist_id: artistId || undefined,
    release_year: year ? Number(year) : undefined,
    release_type: type || undefined,
    sort_by: "release_date",
    order: "desc",
    page,
    limit: PAGE_SIZE,
  };
  const result = useApi(`albums:${JSON.stringify(params)}`, (signal) =>
    api.listAlbums(params, signal),
  );
  const data = result.data;
  const reset = () => setPage(1);

  return (
    <div className="space-y-4">
      <Card className="p-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label htmlFor="album-q" className="block text-sm font-medium text-slate-700">
              Cari album
            </label>
            <input
              id="album-q"
              type="search"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                reset();
              }}
              placeholder="Judul album atau artis"
              maxLength={200}
              autoComplete="off"
              className={inputClass}
            />
          </div>
          <div>
            <label htmlFor="album-artist" className="block text-sm font-medium text-slate-700">
              Grup / artis
            </label>
            <input
              id="album-artist"
              type="search"
              value={artist}
              onChange={(e) => {
                setArtist(e.target.value);
                reset();
              }}
              placeholder="Nama grup"
              maxLength={200}
              autoComplete="off"
              className={inputClass}
            />
          </div>
          <div>
            <label htmlFor="album-year" className="block text-sm font-medium text-slate-700">
              Tahun rilis
            </label>
            <select
              id="album-year"
              value={year}
              onChange={(e) => {
                setYear(e.target.value);
                reset();
              }}
              className={inputClass}
            >
              <option value="">Semua tahun</option>
              {years.map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="album-type" className="block text-sm font-medium text-slate-700">
              Tipe rilisan
            </label>
            <select
              id="album-type"
              value={type}
              onChange={(e) => {
                setType(e.target.value as ReleaseType | "");
                reset();
              }}
              className={inputClass}
            >
              <option value="">Semua tipe</option>
              <option value="album">Album</option>
              <option value="ep">EP / Mini Album</option>
            </select>
          </div>
        </div>
        {artistId ? (
          <p className="mt-3 text-sm text-slate-600">
            Hanya album dari <strong>{initialArtistName ?? "grup terpilih"}</strong>.{" "}
            <button
              type="button"
              onClick={() => {
                setArtistId("");
                reset();
              }}
              className="font-medium text-brand-700 underline-offset-2 hover:underline"
            >
              Tampilkan semua grup
            </button>
          </p>
        ) : null}
      </Card>

      {result.status === "error" ? (
        <ErrorState message={result.error.message} onRetry={result.reload} />
      ) : !data ? (
        <LoadingRows rows={6} label="Memuat katalog album" />
      ) : data.items.length === 0 ? (
        <EmptyState title="Album tidak ditemukan">
          Tidak ada album yang cocok dengan filter ini. Album diisi dengan{" "}
          <code>kpop ingest albums</code> di backend.
        </EmptyState>
      ) : (
        <>
          <p className="text-sm text-slate-600" aria-live="polite">
            {data.total_items} album ditemukan
          </p>
          <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {data.items.map((album) => (
              <li key={album.id}>
                <AlbumCard album={album} />
              </li>
            ))}
          </ul>
          {data.total_pages > 1 ? (
            <nav aria-label="Halaman" className="flex items-center justify-center gap-3 text-sm">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="rounded-md px-3 py-1.5 ring-1 ring-slate-300 disabled:opacity-40"
              >
                Sebelumnya
              </button>
              <span>
                Halaman {data.page} dari {data.total_pages}
              </span>
              <button
                type="button"
                disabled={page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="rounded-md px-3 py-1.5 ring-1 ring-slate-300 disabled:opacity-40"
              >
                Berikutnya
              </button>
            </nav>
          ) : null}
          <p className="text-xs text-slate-500">
            Metadata album dari MusicBrainz; artwork dari Cover Art Archive (atau Spotify bila
            tertaut). Album yang tidak memiliki artwork ditampilkan tanpa cover.
          </p>
        </>
      )}
    </div>
  );
}

export function AlbumCard({ album }: { album: AlbumSummary }) {
  const isGroup = album.artist.artist_type === "group";
  return (
    <article className="space-y-2">
      <AlbumCover src={album.cover_image_url} title={album.title} size="fill" />
      <div className="min-w-0 text-sm">
        <h3 className="line-clamp-2 font-medium text-slate-900">{album.title}</h3>
        <p className="truncate text-slate-600">
          {isGroup ? (
            <Link
              href={`/groups/${album.artist.id}`}
              className="underline-offset-2 hover:underline"
            >
              {album.artist.name}
            </Link>
          ) : (
            album.artist.name
          )}
        </p>
        <p className="text-xs text-slate-500">
          {(album.release_type && RELEASE_TYPE_LABEL[album.release_type]) ??
            album.release_type ??
            "Tipe tidak diketahui"}
          {album.release_date ? ` · ${formatDate(album.release_date)}` : ""}
          {album.track_count !== null ? ` · ${album.track_count} lagu` : ""}
        </p>
        <div className="mt-1 flex flex-wrap gap-1">
          {album.spotify_url ? (
            <a href={album.spotify_url} target="_blank" rel="noopener noreferrer">
              <Badge tone="success">Spotify</Badge>
            </a>
          ) : null}
          {album.musicbrainz_url ? (
            <a href={album.musicbrainz_url} target="_blank" rel="noopener noreferrer">
              <Badge>MusicBrainz</Badge>
            </a>
          ) : null}
        </div>
      </div>
    </article>
  );
}
