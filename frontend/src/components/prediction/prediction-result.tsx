import { formatDate, formatDateTime, formatNumber } from "@/lib/format";
import { HORIZON_LABEL, inputLabel, reasonText, sourceLabel } from "@/lib/prediction";
import type { HorizonPrediction, SalesPredictionResponse } from "@/lib/types";

import { Badge, Card, Notice } from "../ui";

function HorizonResult({ result }: { result: HorizonPrediction }) {
  const title = `Estimasi ${HORIZON_LABEL[result.horizon]}`;
  const window = result.target_window?.start
    ? `${formatDate(result.target_window.start)} – ${formatDate(result.target_window.end)}`
    : null;

  return (
    <Card className="p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
        {result.status === "OK" ? (
          <Badge tone="brand">Estimasi model</Badge>
        ) : result.status === "INSUFFICIENT_DATA" ? (
          <Badge tone="warning">Data tidak cukup</Badge>
        ) : (
          <Badge tone="muted">Model tidak tersedia</Badge>
        )}
      </div>
      {window ? <p className="mt-1 text-xs text-slate-500">Jendela rilis: {window}</p> : null}

      {result.status === "OK" && result.estimated_sales !== null ? (
        <div className="mt-3 space-y-2">
          <p className="text-3xl font-semibold tabular-nums text-slate-900">
            ≈ {formatNumber(result.estimated_sales)}
            <span className="ml-1 text-base font-normal text-slate-500">kopi (estimasi)</span>
          </p>
          {result.estimate_range ? (
            <p className="text-sm text-slate-600">
              Rentang kemungkinan:{" "}
              <span className="tabular-nums">
                {formatNumber(result.estimate_range.lower)} –{" "}
                {formatNumber(result.estimate_range.upper)}
              </span>{" "}
              kopi
              <span className="block text-xs text-slate-500">{result.estimate_range.method}</span>
            </p>
          ) : (
            <p className="text-sm text-slate-500">Rentang ketidakpastian tidak tersedia.</p>
          )}
          <dl className="grid gap-x-4 gap-y-1 text-xs text-slate-600 sm:grid-cols-2">
            <div>
              <dt className="inline text-slate-500">Versi model: </dt>
              <dd className="inline break-all font-mono">{result.model_version}</dd>
            </div>
            <div>
              <dt className="inline text-slate-500">Sumber target: </dt>
              <dd className="inline">{sourceLabel(result.target_source)}</dd>
            </div>
          </dl>
          {result.missing_optional_inputs.length ? (
            <p className="text-xs text-amber-800">
              Input tidak diketahui (diimputasi seperti saat training):{" "}
              {result.missing_optional_inputs.map(inputLabel).join(", ")}.
            </p>
          ) : null}
        </div>
      ) : (
        <div className="mt-3 space-y-1 text-sm text-slate-700">
          <p>{reasonText(result.reason_code, result.message)}</p>
          {result.missing_inputs.length ? (
            <p className="text-xs text-slate-500">
              Data yang dibutuhkan: {result.missing_inputs.map(inputLabel).join(", ")}.
            </p>
          ) : null}
        </div>
      )}
    </Card>
  );
}

export function PredictionResult({ data }: { data: SalesPredictionResponse }) {
  return (
    <div className="space-y-4" aria-label="Hasil prediksi">
      <div className="grid gap-4 md:grid-cols-2">
        {data.results.map((r) => (
          <HorizonResult key={r.horizon} result={r} />
        ))}
      </div>
      <p className="text-xs text-slate-500">
        Dihitung pada {formatDateTime(data.predicted_at)} untuk {data.album.title} —{" "}
        {data.album.artist.name}.
      </p>
      <Notice tone="warning" title="Ini estimasi model, bukan angka penjualan aktual">
        <p>{data.disclaimer}</p>
        <ul className="list-disc space-y-0.5 pl-5">
          {data.limitations.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
      </Notice>
    </div>
  );
}
