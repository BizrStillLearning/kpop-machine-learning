"use client";

import Link from "next/link";

import { useState } from "react";

import { api } from "@/lib/api";
import { currentMonth, formatDateTime, formatMonth, formatScore } from "@/lib/format";
import type {
  MonthlyRankingResponse,
  Paginated,
  RankingBlockingReason,
  RankingDataReadiness,
  RankingItem,
} from "@/lib/types";
import { useApi } from "@/lib/use-api";

import {
  AlbumCover,
  Badge,
  Card,
  cx,
  EmptyState,
  ErrorState,
  LoadingRows,
  Missing,
  Notice,
  Value,
} from "../ui";

type Tab = "main" | "partial";
type StatusFilter = "" | "mtd" | "finalized";
const PAGE_SIZE = 20;

const SOURCE_LABEL = { spotify: "Spotify", youtube: "YouTube" } as const;

const BLOCKING_REASON_LABEL: Record<RankingBlockingReason, string> = {
  RANKING_DECISIONS_PENDING:
    "Keputusan metodologi (penanganan nilai seri, ukuran kohort minimum, sinyal Spotify) masih PENDING, sehingga perhitungan diblokir.",
  SCHEDULER_JOB_DISABLED:
    "Job monthly_ranking tidak ada di SCHEDULER_ENABLED_JOBS, sehingga tidak ada perhitungan otomatis maupun manual.",
  SPOTIFY_NOT_CONFIGURED: "Credential Spotify belum dikonfigurasi di backend.",
  NO_VALID_SPOTIFY_METRICS: "Belum ada metrik Spotify valid untuk periode ini.",
  YOUTUBE_PENDING_COMPLIANCE:
    "Integrasi YouTube dinonaktifkan sampai tinjauan kepatuhan selesai (PENDING).",
  NO_COMPLETE_DATA: "Tidak ada album dengan data Spotify dan YouTube yang lengkap.",
  NOT_CALCULATED: "Ranking belum pernah dihitung untuk periode ini.",
};

export function RankingsView({ initialMonth }: { initialMonth?: string }) {
  const [month, setMonth] = useState(initialMonth ?? currentMonth());
  const [status, setStatus] = useState<StatusFilter>("");
  const [tab, setTab] = useState<Tab>("main");
  const [page, setPage] = useState(1);

  const key = `ranking:${month}:${status}:${tab}:${page}`;
  const result = useApi(key, (signal) =>
    api.monthlyRanking(
      {
        month,
        status: status || undefined,
        include_partial: tab === "partial",
        page,
        limit: PAGE_SIZE,
      },
      signal,
    ),
  );

  const resetPage = () => setPage(1);

  return (
    <div className="space-y-6">
      <Card className="p-4 sm:p-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end">
          <div>
            <label htmlFor="ranking-month" className="block text-sm font-medium text-slate-700">
              Periode
            </label>
            <input
              id="ranking-month"
              type="month"
              value={month}
              max={currentMonth()}
              onChange={(e) => {
                if (/^\d{4}-(0[1-9]|1[0-2])$/.test(e.target.value)) {
                  setMonth(e.target.value);
                  resetPage();
                }
              }}
              className="mt-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="ranking-status" className="block text-sm font-medium text-slate-700">
              Status ranking
            </label>
            <select
              id="ranking-status"
              value={status}
              onChange={(e) => {
                setStatus(e.target.value as StatusFilter);
                resetPage();
              }}
              className="mt-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">Terbaru (finalized jika ada)</option>
              <option value="mtd">Month-to-date (sementara)</option>
              <option value="finalized">Finalized</option>
            </select>
          </div>
        </div>
      </Card>

      {result.status === "error" ? (
        <ErrorState message={result.error.message} onRetry={result.reload} />
      ) : !result.data ? (
        <Card className="p-5">
          <LoadingRows rows={5} label="Memuat ranking" />
        </Card>
      ) : (
        <RankingContent
          data={result.data}
          tab={tab}
          loading={result.status === "loading"}
          onTab={(t) => {
            setTab(t);
            resetPage();
          }}
          onPage={setPage}
          onMonth={(m) => {
            setMonth(m);
            setStatus("");
            resetPage();
          }}
        />
      )}
    </div>
  );
}

function RankingContent({
  data,
  tab,
  loading,
  onTab,
  onPage,
  onMonth,
}: {
  data: MonthlyRankingResponse;
  tab: Tab;
  loading: boolean;
  onTab: (t: Tab) => void;
  onPage: (p: number) => void;
  onMonth: (month: string) => void;
}) {
  const readiness = data.availability.data_readiness;
  const latest = readiness?.latest_available_period;
  const { availability, ranking_run: run } = data;
  const youtubeDisabled = availability.youtube_integration === "DISABLED_PENDING_COMPLIANCE";
  const list = tab === "main" ? data.main_ranking : data.partial_ranking;

  return (
    <div className="space-y-6" aria-busy={loading}>
      {youtubeDisabled || availability.ranking_engine !== "READY" ? (
        <Notice tone="warning" title="Keterbatasan data saat ini">
          {availability.notes.map((note) => (
            <p key={note}>{note}</p>
          ))}
          {availability.pending_decisions.length > 0 ? (
            <div>
              <p className="mt-2 font-medium">Keputusan metodologi yang masih PENDING:</p>
              <ul className="list-disc pl-5">
                {availability.pending_decisions.map((d) => (
                  <li key={d}>{d}</li>
                ))}
              </ul>
            </div>
          ) : null}
        </Notice>
      ) : null}

      {readiness ? <DataReadiness readiness={readiness} period={data.period_month} /> : null}

      <RunMetadata data={data} />

      <div>
        <div
          role="tablist"
          aria-label="Jenis ranking"
          className="flex gap-1 border-b border-slate-200"
        >
          {(
            [
              ["main", "Main Ranking", "COMPLETE"],
              ["partial", "Partial Ranking", "PARTIAL SCORE"],
            ] as const
          ).map(([value, label, badge]) => (
            <button
              key={value}
              type="button"
              role="tab"
              aria-selected={tab === value}
              onClick={() => onTab(value)}
              className={cx(
                "-mb-px flex items-center gap-2 border-b-2 px-3 py-2 text-sm font-medium",
                tab === value
                  ? "border-brand-600 text-brand-700"
                  : "border-transparent text-slate-500 hover:text-slate-800",
              )}
            >
              {label}
              <Badge tone={value === "main" ? "success" : "warning"}>{badge}</Badge>
            </button>
          ))}
        </div>
        <p className="mt-3 text-sm text-slate-500">
          {tab === "main"
            ? "Hanya album dengan data Spotify dan YouTube yang lengkap dan valid (bobot 50% / 50%)."
            : "Album yang hanya memiliki satu sumber data. Skor dihitung 100% dari sumber yang tersedia dan tidak dapat disamakan dengan Main Ranking."}
        </p>
      </div>

      {!run ? (
        <EmptyState title={`Belum ada ranking untuk ${formatMonth(data.period_month)}`}>
          <p>
            Ranking belum dihitung untuk periode ini. Tidak ada peringkat yang ditampilkan sampai
            perhitungan sah tersedia.
          </p>
          {latest && latest !== data.period_month ? (
            <button
              type="button"
              onClick={() => onMonth(latest)}
              className="mt-3 inline-flex min-h-11 items-center rounded-full bg-brand-500 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-600"
            >
              Lihat ranking terakhir ({formatMonth(latest)})
            </button>
          ) : null}
        </EmptyState>
      ) : !list || list.items.length === 0 ? (
        <EmptyState title={tab === "main" ? "Main Ranking kosong" : "Partial Ranking kosong"}>
          {tab === "main"
            ? youtubeDisabled
              ? "Tidak ada album yang memenuhi kebijakan Complete Data Default karena data YouTube belum tersedia."
              : "Tidak ada album dengan data Spotify dan YouTube yang lengkap pada periode ini."
            : "Tidak ada album dengan skor parsial pada periode ini."}
        </EmptyState>
      ) : (
        <RankingTable list={list} tab={tab} onPage={onPage} />
      )}

      <Methodology data={data} />
    </div>
  );
}

function DataReadiness({
  readiness: r,
  period,
}: {
  readiness: RankingDataReadiness;
  period: string;
}) {
  const stats: [string, number][] = [
    ["Album di katalog", r.albums_total],
    ["Tertaut ke Spotify", r.albums_spotify_linked],
    ["Metrik Spotify valid", r.albums_with_valid_spotify],
    ["Metrik YouTube", r.albums_with_youtube_metrics],
    ["Data lengkap (kedua sumber)", r.albums_with_both_sources],
    ["Hanya satu sumber", r.albums_with_one_source],
    ["Video YouTube tertaut", r.albums_with_primary_video],
    ["Ranking run tersimpan", r.ranking_runs_total],
  ];
  return (
    <Card className="p-5" aria-labelledby="ranking-readiness">
      <h2 id="ranking-readiness" className="font-display text-xl tracking-wide text-ink">
        Kesiapan data {formatMonth(period)}
      </h2>
      <p className="mt-1 text-xs text-slate-500">
        Angka langsung dari database untuk periode ini. Album tanpa metrik tidak diberi nilai nol.
      </p>
      <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {stats.map(([label, value]) => (
          <div key={label} className="rounded-xl bg-slate-50 px-3 py-2">
            <dt className="text-xs text-slate-500">{label}</dt>
            <dd className="text-lg font-semibold tabular-nums text-ink">
              {value.toLocaleString("id-ID")}
            </dd>
          </div>
        ))}
      </dl>
      <p className="mt-3 text-xs text-slate-500">
        Snapshot Spotify terakhir yang berhasil:{" "}
        {formatDateTime(r.last_spotify_snapshot_at) ?? "belum pernah"}
        {" · "}Periode ranking terakhir:{" "}
        {r.latest_available_period ? formatMonth(r.latest_available_period) : "belum ada"}
      </p>
      {r.blocking_reasons.length ? (
        <div className="mt-3">
          <h3 className="text-sm font-medium text-slate-700">Penyebab ranking belum tersedia</h3>
          <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-slate-700">
            {r.blocking_reasons.map((reason) => (
              <li key={reason}>{BLOCKING_REASON_LABEL[reason] ?? reason}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </Card>
  );
}

function RunMetadata({ data }: { data: MonthlyRankingResponse }) {
  const run = data.ranking_run;
  return (
    <Card className="p-4 sm:p-5">
      <dl aria-label="Metadata ranking" className="grid grid-cols-2 gap-4 text-sm md:grid-cols-4">
        <div>
          <dt className="text-xs text-slate-500">Periode</dt>
          <dd className="font-medium">{formatMonth(data.period_month)}</dd>
        </div>
        <div>
          <dt className="text-xs text-slate-500">Status</dt>
          <dd>
            {run ? (
              <Badge tone={run.ranking_status === "finalized" ? "success" : "brand"}>
                {run.ranking_status === "finalized" ? "Finalized" : "Month-to-date"}
              </Badge>
            ) : (
              <Missing label="Belum dihitung" />
            )}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-slate-500">Dihitung pada</dt>
          <dd>{run ? formatDateTime(run.calculated_at) : <Missing label="—" />}</dd>
        </div>
        <div>
          <dt className="text-xs text-slate-500">Album dievaluasi</dt>
          <dd className="tabular-nums">{run?.total_albums_evaluated ?? <Missing label="—" />}</dd>
        </div>
      </dl>
    </Card>
  );
}

function RankingTable({
  list,
  tab,
  onPage,
}: {
  list: Paginated<RankingItem>;
  tab: Tab;
  onPage: (p: number) => void;
}) {
  return (
    <Card className="overflow-hidden">
      <ol
        aria-label={tab === "main" ? "Main Ranking" : "Partial Ranking"}
        className="divide-y divide-slate-100"
      >
        {list.items.map((item) => (
          <li
            key={item.album.id}
            className="grid grid-cols-[2.5rem_auto_1fr] items-center gap-3 px-4 py-3 transition-colors hover:bg-brand-50/50 sm:grid-cols-[3.5rem_auto_1fr_auto]"
          >
            <span
              className={cx(
                "text-center font-display text-3xl tabular-nums",
                item.rank_position <= 3 ? "text-accent-700" : "text-brand-700",
              )}
            >
              {item.rank_position}
            </span>
            <AlbumCover src={item.album.cover_image_url} title={item.album.title} size="md" />
            <div className="min-w-0">
              <p className="truncate font-semibold text-ink">
                <Link href={`/albums/${item.album.id}`} className="hover:text-brand-700">
                  {item.album.title}
                </Link>
              </p>
              <p className="truncate text-sm text-slate-500">{item.album.artist.name}</p>
              <div className="mt-1 flex flex-wrap items-center gap-1">
                {item.score_type === "PARTIAL_SCORE" ? (
                  <Badge tone="warning">PARTIAL SCORE</Badge>
                ) : (
                  <Badge tone="success">COMPLETE</Badge>
                )}
                <span className="text-xs text-slate-500">
                  Sumber: {item.available_sources.map((s) => SOURCE_LABEL[s]).join(" + ")}
                </span>
              </div>
            </div>
            <dl className="col-span-3 grid grid-cols-3 gap-3 text-right text-sm sm:col-span-1 sm:w-80">
              <div>
                <dt className="text-xs text-slate-500">Skor</dt>
                <dd className="font-semibold tabular-nums">{formatScore(item.composite_score)}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Spotify pct.</dt>
                <dd>
                  <Value value={formatScore(item.spotify_percentile)} />
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">YouTube pct.</dt>
                <dd>
                  <Value value={formatScore(item.youtube_percentile)} />
                </dd>
              </div>
            </dl>
          </li>
        ))}
      </ol>
      {list.total_pages > 1 ? (
        <nav
          aria-label="Halaman ranking"
          className="flex items-center justify-between border-t border-slate-100 px-4 py-3 text-sm"
        >
          <button
            type="button"
            disabled={list.page <= 1}
            onClick={() => onPage(list.page - 1)}
            className="min-h-11 rounded-full bg-white px-4 py-2 font-medium ring-1 ring-slate-300 hover:ring-brand-500 disabled:opacity-40"
          >
            Sebelumnya
          </button>
          <span className="tabular-nums text-slate-500">
            Halaman {list.page} dari {list.total_pages}
          </span>
          <button
            type="button"
            disabled={list.page >= list.total_pages}
            onClick={() => onPage(list.page + 1)}
            className="min-h-11 rounded-full bg-white px-4 py-2 font-medium ring-1 ring-slate-300 hover:ring-brand-500 disabled:opacity-40"
          >
            Berikutnya
          </button>
        </nav>
      ) : null}
    </Card>
  );
}

function Methodology({ data }: { data: MonthlyRankingResponse }) {
  const m = data.methodology;
  return (
    <Card className="p-4 sm:p-5">
      <h2 className="text-sm font-semibold text-slate-900">Metodologi</h2>
      <dl className="mt-3 grid gap-3 text-sm md:grid-cols-2">
        <div>
          <dt className="text-xs text-slate-500">Identitas</dt>
          <dd>{data.ranking_identity}</dd>
        </div>
        <div>
          <dt className="text-xs text-slate-500">Bobot</dt>
          <dd>
            Spotify {Math.round((m.weights.spotify ?? 0) * 100)}% · YouTube{" "}
            {Math.round((m.weights.youtube ?? 0) * 100)}%
          </dd>
        </div>
        <div>
          <dt className="text-xs text-slate-500">Normalisasi</dt>
          <dd>{m.normalization}</dd>
        </div>
        <div>
          <dt className="text-xs text-slate-500">Kebijakan data hilang</dt>
          <dd>{m.missing_data_policy}</dd>
        </div>
        <div>
          <dt className="text-xs text-slate-500">Metrik YouTube</dt>
          <dd>{m.youtube_metric}</dd>
        </div>
        <div>
          <dt className="text-xs text-slate-500">Metrik Spotify</dt>
          <dd>{m.spotify_metric}</dd>
        </div>
        <div className="md:col-span-2">
          <dt className="text-xs text-slate-500">Sumber data</dt>
          <dd>{m.sources.join(", ")}</dd>
        </div>
      </dl>
    </Card>
  );
}
