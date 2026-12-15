"use client";

import { useState } from "react";

import { api, type ListAlbumsParams } from "@/lib/api";
import { useApi, useDebounced } from "@/lib/use-api";

import { AlbumCard } from "../cards";
import {
  Card,
  CardGridSkeleton,
  EmptyState,
  ErrorState,
  fieldClass,
  labelClass,
  Pagination,
} from "../ui";

const PAGE_SIZE = 24;
const FIRST_YEAR = 2012;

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
  const [order, setOrder] = useState<"desc" | "asc">("desc");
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
    order,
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
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label htmlFor="album-q" className={labelClass}>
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
              className={fieldClass}
            />
          </div>
          <div>
            <label htmlFor="album-artist" className={labelClass}>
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
              className={fieldClass}
            />
          </div>
          <div>
            <label htmlFor="album-year" className={labelClass}>
              Tahun rilis
            </label>
            <select
              id="album-year"
              value={year}
              onChange={(e) => {
                setYear(e.target.value);
                reset();
              }}
              className={fieldClass}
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
            <label htmlFor="album-type" className={labelClass}>
              Tipe rilisan
            </label>
            <select
              id="album-type"
              value={type}
              onChange={(e) => {
                setType(e.target.value as ReleaseType | "");
                reset();
              }}
              className={fieldClass}
            >
              <option value="">Semua tipe</option>
              <option value="album">Album</option>
              <option value="ep">EP / Mini Album</option>
            </select>
          </div>
          <div>
            <label htmlFor="album-order" className={labelClass}>
              Urutkan
            </label>
            <select
              id="album-order"
              value={order}
              onChange={(e) => {
                setOrder(e.target.value as "desc" | "asc");
                reset();
              }}
              className={fieldClass}
            >
              <option value="desc">Rilis terbaru</option>
              <option value="asc">Rilis terlama</option>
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
        <CardGridSkeleton count={8} label="Memuat katalog album" />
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
          <ul className="grid grid-cols-2 gap-x-4 gap-y-6 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
            {data.items.map((album) => (
              <li key={album.id}>
                <AlbumCard album={album} />
              </li>
            ))}
          </ul>
          <Pagination page={data.page} totalPages={data.total_pages} onPage={setPage} />
          <p className="text-xs text-slate-500">
            Metadata album dari MusicBrainz; artwork dari Cover Art Archive (atau Spotify bila
            tertaut). Album yang tidak memiliki artwork ditampilkan tanpa cover.
          </p>
        </>
      )}
    </div>
  );
}
