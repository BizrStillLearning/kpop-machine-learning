"use client";

import { useState } from "react";

import { api } from "@/lib/api";
import { MAX_COMPARE } from "@/lib/compare-selection";
import { formatDate } from "@/lib/format";
import type { AlbumSummary } from "@/lib/types";
import { useApi, useDebounced } from "@/lib/use-api";

import { AlbumCover, EmptyState, ErrorState, LoadingRows } from "../ui";

export function AlbumSearch({
  selectedIds,
  onSelect,
  maxSelected = MAX_COMPARE,
  actionLabel = "Tambah",
}: {
  selectedIds: string[];
  onSelect: (album: AlbumSummary) => void;
  /** Disables further selection once reached (comparison: 4). */
  maxSelected?: number;
  /** Verb on the result buttons ("Tambah" for comparison, "Pilih" for prediction). */
  actionLabel?: string;
}) {
  const [term, setTerm] = useState("");
  const debounced = useDebounced(term.trim(), 300);
  const result = useApi(debounced ? `search:${debounced}` : null, (signal) =>
    api.listAlbums({ search: debounced, limit: 8 }, signal),
  );
  const full = selectedIds.length >= maxSelected;

  return (
    <div className="space-y-3">
      <label htmlFor="album-search" className="block text-sm font-medium text-slate-700">
        Cari album atau artis
      </label>
      <input
        id="album-search"
        type="search"
        value={term}
        onChange={(e) => setTerm(e.target.value)}
        placeholder="Contoh: judul album atau nama artis"
        maxLength={200}
        autoComplete="off"
        className="min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-base shadow-sm sm:text-sm placeholder:text-slate-400 focus:border-brand-500 focus:outline-none"
      />

      {!debounced ? (
        <p className="text-sm text-slate-500">
          Ketik untuk mencari album dari katalog yang dipantau.
        </p>
      ) : result.status === "error" ? (
        <ErrorState message={result.error.message} onRetry={result.reload} />
      ) : result.status === "loading" && !result.data ? (
        <LoadingRows rows={3} label="Memuat hasil pencarian" />
      ) : result.data && result.data.items.length === 0 ? (
        <EmptyState title="Album tidak ditemukan">
          Tidak ada album di katalog yang cocok dengan “{debounced}”.
        </EmptyState>
      ) : result.data ? (
        <ul
          aria-label="Hasil pencarian"
          className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white"
        >
          {result.data.items.map((album) => {
            const selected = selectedIds.includes(album.id);
            return (
              <li key={album.id} className="flex items-center gap-3 px-3 py-2.5">
                <AlbumCover src={album.cover_image_url} title={album.title} size="sm" />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-slate-900">
                    {album.title}
                    {album.title_disambiguation ? (
                      <span className="font-normal text-slate-500">
                        {" "}
                        ({album.title_disambiguation})
                      </span>
                    ) : null}
                  </p>
                  <p className="truncate text-xs text-slate-500">
                    {album.artist.name}
                    {album.release_date ? ` · ${formatDate(album.release_date)}` : ""}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => onSelect(album)}
                  disabled={selected || full}
                  aria-label={
                    selected ? `${album.title} sudah dipilih` : `${actionLabel} ${album.title}`
                  }
                  className="shrink-0 min-h-11 rounded-full bg-brand-500 px-3 py-1.5 text-xs font-medium text-white hover:bg-brand-600 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
                >
                  {selected ? "Dipilih" : full ? "Penuh" : actionLabel}
                </button>
              </li>
            );
          })}
          {result.data.total_items > result.data.items.length ? (
            <li className="px-3 py-2 text-xs text-slate-500">
              Menampilkan {result.data.items.length} dari {result.data.total_items} hasil — perjelas
              kata kunci.
            </li>
          ) : null}
        </ul>
      ) : null}
    </div>
  );
}
