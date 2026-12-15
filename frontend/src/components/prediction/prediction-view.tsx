"use client";

import { useState } from "react";

import { api } from "@/lib/api";
import { formatDate, formatNumber, RELEASE_TYPE_LABEL } from "@/lib/format";
import { HORIZONS, reasonText } from "@/lib/prediction";
import type { AlbumSummary } from "@/lib/types";
import { useApi } from "@/lib/use-api";

import { AlbumSearch } from "../compare/album-search";
import { AlbumCover, Card, EmptyState, ErrorState, LoadingRows, Notice, Value } from "../ui";
import { ModelCard } from "./model-status";
import { PredictionResult } from "./prediction-result";

function SelectedAlbum({ album, onClear }: { album: AlbumSummary; onClear: () => void }) {
  return (
    <Card className="flex flex-col gap-4 p-4 sm:flex-row sm:items-center">
      <AlbumCover src={album.cover_image_url} title={album.title} size="md" />
      <div className="min-w-0 flex-1">
        <p className="truncate font-semibold text-slate-900">{album.title}</p>
        <p className="truncate text-sm text-slate-600">{album.artist.name}</p>
        <dl className="mt-2 grid grid-cols-1 gap-x-6 gap-y-1 text-xs text-slate-600 sm:grid-cols-3">
          <div>
            <dt className="text-slate-500">Tanggal rilis (T0)</dt>
            <dd>
              <Value value={formatDate(album.release_date)} />
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Tipe rilis</dt>
            <dd>
              <Value
                value={
                  album.release_type
                    ? (RELEASE_TYPE_LABEL[album.release_type] ?? album.release_type)
                    : null
                }
              />
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Jumlah track</dt>
            <dd>
              <Value value={formatNumber(album.track_count)} />
            </dd>
          </div>
        </dl>
      </div>
      <button
        type="button"
        onClick={onClear}
        className="self-start rounded-md px-3 py-1.5 text-sm font-medium text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50 sm:self-center"
      >
        Ganti album
      </button>
    </Card>
  );
}

export function PredictionView() {
  const models = useApi("models:active", (signal) => api.activeModels(signal));
  const [album, setAlbum] = useState<AlbumSummary | null>(null);
  const [request, setRequest] = useState<{ albumId: string; n: number } | null>(null);

  const prediction = useApi(request ? `predict:${request.albumId}:${request.n}` : null, (signal) =>
    api.predictSales(request?.albumId ?? "", HORIZONS, signal),
  );

  const status = models.data?.feature_status;
  const unavailable = status === "UNAVAILABLE";

  const select = (next: AlbumSummary) => {
    setAlbum(next);
    setRequest(null);
  };

  return (
    <div className="space-y-6">
      <section aria-labelledby="model-status-heading" className="space-y-3">
        <h2 id="model-status-heading" className="font-display text-xl tracking-wide text-ink">
          Status model
        </h2>
        {models.status === "error" ? (
          <ErrorState
            title="Status model tidak dapat dimuat"
            message={models.error.message}
            onRetry={models.reload}
          />
        ) : !models.data ? (
          <LoadingRows rows={2} label="Memuat status model" />
        ) : (
          <>
            {unavailable ? (
              <Notice tone="warning" title="Prediksi penjualan belum tersedia">
                <p>
                  Belum ada model yang lolos evaluasi dan dikonfigurasi di server, sehingga tidak
                  ada estimasi yang ditampilkan. Aplikasi tidak memakai angka contoh atau model
                  dummy sebagai pengganti.
                </p>
              </Notice>
            ) : status === "PARTIAL" ? (
              <Notice title="Sebagian model tersedia">
                <p>Hanya horizon dengan model aktif yang akan menghasilkan estimasi.</p>
              </Notice>
            ) : null}
            <div className="grid gap-4 md:grid-cols-2">
              {models.data.models.map((m) => (
                <ModelCard key={m.horizon} model={m} />
              ))}
            </div>
          </>
        )}
      </section>

      <section aria-labelledby="album-heading" className="space-y-3">
        <h2 id="album-heading" className="font-display text-xl tracking-wide text-ink">
          Pilih album
        </h2>
        {album ? (
          <SelectedAlbum
            album={album}
            onClear={() => {
              setAlbum(null);
              setRequest(null);
            }}
          />
        ) : (
          <AlbumSearch
            selectedIds={[]}
            onSelect={select}
            maxSelected={Number.POSITIVE_INFINITY}
            actionLabel="Pilih"
          />
        )}
      </section>

      <section aria-labelledby="result-heading" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="result-heading" className="font-display text-xl tracking-wide text-ink">
            Estimasi penjualan
          </h2>
          <button
            type="button"
            disabled={!album || !models.data || unavailable || prediction.status === "loading"}
            onClick={() => album && setRequest((r) => ({ albumId: album.id, n: (r?.n ?? 0) + 1 }))}
            className="min-h-11 rounded-full bg-brand-500 px-4 py-2 text-sm font-medium text-white hover:bg-brand-600 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
          >
            {prediction.status === "loading" ? "Menghitung…" : "Prediksi 7 & 30 hari"}
          </button>
        </div>

        {unavailable ? (
          <EmptyState title="Prediksi tidak dapat dijalankan">
            Fitur akan aktif setelah model hasil riset lolos promotion gate dan dikonfigurasi oleh
            operator.
          </EmptyState>
        ) : !album ? (
          <EmptyState title="Belum ada album dipilih">
            Cari dan pilih satu album, lalu jalankan prediksi.
          </EmptyState>
        ) : prediction.status === "idle" ? (
          <EmptyState title="Siap memprediksi">
            Tekan “Prediksi 7 &amp; 30 hari” untuk menghitung estimasi album ini.
          </EmptyState>
        ) : prediction.status === "loading" ? (
          <LoadingRows rows={2} label="Menghitung prediksi" />
        ) : prediction.status === "error" ? (
          prediction.error.code === "MODEL_UNAVAILABLE" ? (
            <Notice tone="warning" title="Model tidak tersedia">
              <p>{reasonText(null, prediction.error.message)}</p>
            </Notice>
          ) : (
            <ErrorState
              title={
                prediction.error.code === "NOT_FOUND"
                  ? "Album tidak ditemukan"
                  : "Prediksi gagal dijalankan"
              }
              message={prediction.error.message}
              onRetry={prediction.reload}
            />
          )
        ) : (
          <PredictionResult data={prediction.data} />
        )}
      </section>
    </div>
  );
}
