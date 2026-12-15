"use client";

import { useState } from "react";

import { api, type ListGroupsParams } from "@/lib/api";
import type { Generation, GroupCategory } from "@/lib/types";
import { useApi, useDebounced } from "@/lib/use-api";

import { GroupCard } from "../cards";
import {
  Card,
  CardGridSkeleton,
  EmptyState,
  ErrorState,
  fieldClass,
  labelClass,
  Notice,
  Pagination,
} from "../ui";

const PAGE_SIZE = 24;

type Sort = "name" | "debut_new" | "debut_old";
const SORTS: Record<Sort, Pick<ListGroupsParams, "sort_by" | "order">> = {
  name: { sort_by: "name", order: "asc" },
  debut_new: { sort_by: "debut_year", order: "desc" },
  debut_old: { sort_by: "debut_year", order: "asc" },
};

export function GroupsDirectory({
  initialGeneration,
  initialCategory,
}: {
  initialGeneration?: Generation;
  initialCategory?: GroupCategory;
}) {
  const [term, setTerm] = useState("");
  const [generation, setGeneration] = useState<Generation | "">(initialGeneration ?? "");
  const [category, setCategory] = useState<GroupCategory | "">(initialCategory ?? "");
  const [sort, setSort] = useState<Sort>("name");
  const [page, setPage] = useState(1);
  const search = useDebounced(term.trim(), 300);

  const params: ListGroupsParams = {
    search: search || undefined,
    generation: generation || undefined,
    group_category: category || undefined,
    ...SORTS[sort],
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
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[2fr_1fr_1fr_1fr]">
          <div>
            <label htmlFor="group-search" className={labelClass}>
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
              className={fieldClass}
            />
          </div>
          <div>
            <label htmlFor="group-generation" className={labelClass}>
              Generasi
            </label>
            <select
              id="group-generation"
              value={generation}
              onChange={(e) => {
                setGeneration(e.target.value as Generation | "");
                setPage(1);
              }}
              className={fieldClass}
            >
              <option value="">Semua generasi</option>
              <option value="gen3">Gen 3 (2012–2017)</option>
              <option value="gen4">Gen 4 (2018–2022)</option>
              <option value="gen5">Gen 5 (2023–sekarang)</option>
            </select>
          </div>
          <div>
            <label htmlFor="group-category" className={labelClass}>
              Tipe grup
            </label>
            <select
              id="group-category"
              value={category}
              onChange={(e) => {
                setCategory(e.target.value as GroupCategory | "");
                setPage(1);
              }}
              className={fieldClass}
            >
              <option value="">Semua tipe</option>
              <option value="boy_group">Boy group</option>
              <option value="girl_group">Girl group</option>
              <option value="coed_group">Co-ed group</option>
            </select>
          </div>
          <div>
            <label htmlFor="group-sort" className={labelClass}>
              Urutkan
            </label>
            <select
              id="group-sort"
              value={sort}
              onChange={(e) => {
                setSort(e.target.value as Sort);
                setPage(1);
              }}
              className={fieldClass}
            >
              <option value="name">Nama (A–Z)</option>
              <option value="debut_new">Debut terbaru</option>
              <option value="debut_old">Debut terlama</option>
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
        <CardGridSkeleton count={8} label="Memuat daftar grup" />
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
          <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {data.items.map((group) => (
              <li key={group.id}>
                <GroupCard group={group} />
              </li>
            ))}
          </ul>
          <Pagination page={data.page} totalPages={data.total_pages} onPage={setPage} />
        </>
      )}
    </div>
  );
}
