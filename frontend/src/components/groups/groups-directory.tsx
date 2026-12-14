"use client";

import Link from "next/link";
import { useState } from "react";

import { api, type ListGroupsParams } from "@/lib/api";
import { GENERATION_LABEL, GROUP_CATEGORY_LABEL, GROUP_STATUS_LABEL } from "@/lib/format";
import type { Generation, GroupCategory, GroupSummary } from "@/lib/types";
import { useApi, useDebounced } from "@/lib/use-api";

import { AlbumCover, Badge, Card, EmptyState, ErrorState, LoadingRows, Notice } from "../ui";

const PAGE_SIZE = 24;

const selectClass =
  "rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-brand-500 focus:outline-none";

export function GroupsDirectory() {
  const [term, setTerm] = useState("");
  const [generation, setGeneration] = useState<Generation | "">("");
  const [category, setCategory] = useState<GroupCategory | "">("");
  const [page, setPage] = useState(1);
  const search = useDebounced(term.trim(), 300);

  const params: ListGroupsParams = {
    search: search || undefined,
    generation: generation || undefined,
    group_category: category || undefined,
    page,
    limit: PAGE_SIZE,
  };
  const result = useApi(`groups:${JSON.stringify(params)}`, (signal) =>
    api.listGroups(params, signal),
  );
  const data = result.data;

  return (
    <div className="space-y-4">
      <Card className="p-4">
        <div className="grid gap-3 sm:grid-cols-[1fr_auto_auto]">
          <div>
            <label htmlFor="group-search" className="block text-sm font-medium text-slate-700">
              Cari grup
            </label>
            <input
              id="group-search"
              type="search"
              value={term}
              onChange={(e) => {
                setTerm(e.target.value);
                setPage(1);
              }}
              placeholder="Nama grup atau nama alternatif"
              maxLength={200}
              autoComplete="off"
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm placeholder:text-slate-400 focus:border-brand-500 focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="group-generation" className="block text-sm font-medium text-slate-700">
              Generasi
            </label>
            <select
              id="group-generation"
              value={generation}
              onChange={(e) => {
                setGeneration(e.target.value as Generation | "");
                setPage(1);
              }}
              className={`mt-1 w-full ${selectClass}`}
            >
              <option value="">Semua generasi</option>
              <option value="gen3">Gen 3 (2012–2017)</option>
              <option value="gen4">Gen 4 (2018–2022)</option>
              <option value="gen5">Gen 5 (2023–sekarang)</option>
            </select>
          </div>
          <div>
            <label htmlFor="group-category" className="block text-sm font-medium text-slate-700">
              Tipe grup
            </label>
            <select
              id="group-category"
              value={category}
              onChange={(e) => {
                setCategory(e.target.value as GroupCategory | "");
                setPage(1);
              }}
              className={`mt-1 w-full ${selectClass}`}
            >
              <option value="">Semua tipe</option>
              <option value="boy_group">Boy group</option>
              <option value="girl_group">Girl group</option>
              <option value="coed_group">Co-ed group</option>
            </select>
          </div>
        </div>
      </Card>

      {data ? (
        <Notice title="Tentang data katalog">
          <p>{data.source_note}</p>
          <p>{data.generation_note}</p>
        </Notice>
      ) : null}

      {result.status === "error" ? (
        <ErrorState message={result.error.message} onRetry={result.reload} />
      ) : !data ? (
        <LoadingRows rows={6} label="Memuat daftar grup" />
      ) : data.items.length === 0 ? (
        <EmptyState title="Grup tidak ditemukan">
          Tidak ada grup yang cocok dengan filter ini. Jika katalog masih kosong, jalankan{" "}
          <code>kpop ingest catalog</code> di backend.
        </EmptyState>
      ) : (
        <>
          <p className="text-sm text-slate-600" aria-live="polite">
            {data.total_items} grup ditemukan
          </p>
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {data.items.map((group) => (
              <li key={group.id}>
                <GroupCard group={group} />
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
        </>
      )}
    </div>
  );
}

function GroupCard({ group }: { group: GroupSummary }) {
  return (
    <Link
      href={`/groups/${group.id}`}
      className="flex h-full gap-3 rounded-xl border border-slate-200 bg-white p-3 shadow-sm hover:border-brand-300 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
    >
      <AlbumCover src={group.image_url} title={group.name} />
      <div className="min-w-0 space-y-1">
        <p className="truncate font-medium text-slate-900">{group.name}</p>
        <p className="truncate text-xs text-slate-500">
          {group.debut_year ?? "Tahun debut tidak tersedia"}
          {group.agency_name ? ` · ${group.agency_name}` : ""}
        </p>
        <div className="flex flex-wrap gap-1">
          {group.generation ? (
            <Badge tone="brand">{GENERATION_LABEL[group.generation]}</Badge>
          ) : null}
          {group.group_category ? (
            <Badge>{GROUP_CATEGORY_LABEL[group.group_category]}</Badge>
          ) : (
            <Badge tone="muted">Tipe belum terverifikasi</Badge>
          )}
          {group.status !== "active" ? (
            <Badge tone="muted">{GROUP_STATUS_LABEL[group.status]}</Badge>
          ) : null}
        </div>
      </div>
    </Link>
  );
}
