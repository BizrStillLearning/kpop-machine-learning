"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useMemo, useState } from "react";

import { api } from "@/lib/api";
import {
  addId,
  canCompare,
  MAX_COMPARE,
  MIN_COMPARE,
  parseIdsParam,
  removeId,
  serializeIds,
} from "@/lib/compare-selection";
import type { AlbumSummary } from "@/lib/types";
import { useApi } from "@/lib/use-api";

import { Badge, Card, ErrorState, LoadingRows, Notice } from "../ui";
import { AlbumSearch } from "./album-search";
import { ComparisonResult } from "./comparison-result";

const ADD_ERRORS = {
  duplicate: "Album ini sudah ada di daftar perbandingan.",
  full: `Maksimal ${MAX_COMPARE} album dapat dibandingkan.`,
  invalid: "ID album tidak valid.",
} as const;

export function CompareView() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const initial = useMemo(() => parseIdsParam(searchParams.get("ids")), [searchParams]);

  const [ids, setIds] = useState<string[]>(initial.ids);
  const [labels, setLabels] = useState<Record<string, AlbumSummary>>({});
  const [feedback, setFeedback] = useState<string | null>(null);
  // Shared links with 2–4 valid IDs compare immediately.
  const [comparedIds, setComparedIds] = useState<string[] | null>(
    canCompare(initial.ids) ? initial.ids : null,
  );

  const syncUrl = useCallback(
    (next: string[]) => {
      const qs = next.length ? `?ids=${serializeIds(next)}` : "";
      router.replace(`${pathname}${qs}`, { scroll: false });
    },
    [pathname, router],
  );

  const select = (album: AlbumSummary) => {
    const result = addId(ids, album.id);
    if (!result.ok) {
      setFeedback(ADD_ERRORS[result.reason]);
      return;
    }
    setFeedback(null);
    setLabels((prev) => ({ ...prev, [album.id]: album }));
    setIds(result.ids);
    syncUrl(result.ids);
  };

  const remove = (id: string) => {
    const next = removeId(ids, id);
    setFeedback(null);
    setIds(next);
    syncUrl(next);
  };

  const comparison = useApi(comparedIds ? `compare:${serializeIds(comparedIds)}` : null, (signal) =>
    api.compareAlbums(comparedIds ?? [], signal),
  );

  // Titles for IDs that arrived via a shared URL come from the comparison response.
  const titleOf = (id: string) =>
    labels[id]?.title ??
    comparison.data?.albums.find((a) => a.id === id)?.title ??
    `Album ${id.slice(0, 8)}…`;

  const selectionChanged = comparedIds !== null && serializeIds(comparedIds) !== serializeIds(ids);
  const missingIds = comparison.status === "error" ? comparison.error.missingAlbumIds : [];

  return (
    <div className="grid gap-6 lg:grid-cols-[22rem_1fr]">
      <div className="space-y-6">
        <Card className="p-4 sm:p-5">
          <AlbumSearch selectedIds={ids} onSelect={select} />
        </Card>

        <Card className="p-4 sm:p-5">
          <div className="flex items-baseline justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Daftar perbandingan</h2>
            <span className="text-xs tabular-nums text-slate-500" aria-live="polite">
              {ids.length}/{MAX_COMPARE} dipilih
            </span>
          </div>
          {ids.length === 0 ? (
            <p className="mt-3 text-sm text-slate-500">
              Belum ada album dipilih. Pilih {MIN_COMPARE}–{MAX_COMPARE} album dari hasil pencarian.
            </p>
          ) : (
            <ul className="mt-3 space-y-2" aria-label="Album terpilih">
              {ids.map((id) => (
                <li
                  key={id}
                  className="flex items-center justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2"
                >
                  <span className="flex min-w-0 items-center gap-2">
                    <span className="truncate text-sm text-slate-800">{titleOf(id)}</span>
                    {missingIds.includes(id) ? <Badge tone="danger">Tidak ditemukan</Badge> : null}
                  </span>
                  <button
                    type="button"
                    onClick={() => remove(id)}
                    aria-label={`Hapus ${titleOf(id)}`}
                    className="shrink-0 rounded-md px-2 py-1 text-xs font-medium text-slate-500 hover:bg-slate-200 hover:text-slate-800"
                  >
                    Hapus
                  </button>
                </li>
              ))}
            </ul>
          )}
          {feedback ? (
            <p role="alert" className="mt-3 text-sm text-amber-700">
              {feedback}
            </p>
          ) : null}
          {initial.rejected.length > 0 ? (
            <p className="mt-3 text-xs text-amber-700">
              {initial.rejected.length} ID dari tautan diabaikan (tidak valid, duplikat, atau
              melebihi {MAX_COMPARE}).
            </p>
          ) : null}
          <button
            type="button"
            disabled={!canCompare(ids)}
            onClick={() => setComparedIds([...ids])}
            className="mt-4 w-full min-h-11 rounded-full bg-brand-500 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-600 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
          >
            Bandingkan {ids.length >= MIN_COMPARE ? `${ids.length} album` : ""}
          </button>
          {!canCompare(ids) ? (
            <p className="mt-2 text-xs text-slate-500">
              Pilih minimal {MIN_COMPARE} album untuk membandingkan.
            </p>
          ) : null}
        </Card>
      </div>

      <div className="min-w-0 space-y-4">
        {selectionChanged ? (
          <Notice title="Pilihan berubah">
            Klik “Bandingkan” untuk memperbarui hasil perbandingan.
          </Notice>
        ) : null}
        {comparedIds === null ? (
          <Card className="p-8 text-center">
            <p className="font-medium text-slate-800">Bandingkan 2–4 album K-pop</p>
            <p className="mx-auto mt-2 max-w-md text-sm text-slate-500">
              Hasil menampilkan metadata, Spotify popularity, dan status data dari setiap sumber.
              Data yang tidak tersedia ditampilkan apa adanya — tidak pernah diganti dengan 0.
            </p>
          </Card>
        ) : comparison.status === "loading" || comparison.status === "idle" ? (
          <Card className="p-5">
            <LoadingRows rows={comparedIds.length} label="Memuat perbandingan" />
          </Card>
        ) : comparison.status === "error" ? (
          missingIds.length > 0 ? (
            <ErrorState
              title="Sebagian album tidak ditemukan"
              message={`${missingIds.length} album tidak ada di katalog. Hapus dari daftar lalu bandingkan lagi.`}
            />
          ) : (
            <ErrorState message={comparison.error.message} onRetry={comparison.reload} />
          )
        ) : comparison.data ? (
          <ComparisonResult data={comparison.data} />
        ) : null}
      </div>
    </div>
  );
}
