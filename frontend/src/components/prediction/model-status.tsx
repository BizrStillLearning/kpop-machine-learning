import { formatDate, formatDateTime, formatNumber } from "@/lib/format";
import {
  formatDecimal,
  formatPercent,
  HORIZON_LABEL,
  reasonText,
  sourceLabel,
} from "@/lib/prediction";
import type { ModelInfo } from "@/lib/types";

import { Badge, Card, Value } from "../ui";

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-3 py-1">
      <dt className="text-slate-500">{label}</dt>
      <dd className="text-right text-slate-800">{children}</dd>
    </div>
  );
}

/** Quality information for one horizon's model (test-set metrics recorded at training time). */
export function ModelCard({ model }: { model: ModelInfo }) {
  const m = model.test_metrics;
  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-slate-900">
          Model {HORIZON_LABEL[model.horizon]}
        </h3>
        {model.status === "AVAILABLE" ? (
          <Badge tone="success">Aktif · {model.artifact_label ?? "RESEARCH_ONLY"}</Badge>
        ) : (
          <Badge tone="muted">Tidak tersedia</Badge>
        )}
      </div>
      {model.status === "UNAVAILABLE" ? (
        <p className="mt-2 text-sm text-slate-600">
          {reasonText(model.reason_code, model.message)}
        </p>
      ) : (
        <dl className="mt-2 divide-y divide-slate-100 text-sm">
          <Row label="Versi model">
            <span className="break-all font-mono text-xs">{model.model_version}</span>
          </Row>
          <Row label="Algoritma">
            <Value value={model.algorithm} />
          </Row>
          <Row label="Sumber target">
            <Value value={sourceLabel(model.target_source)} />
          </Row>
          <Row label="Dataset">
            <Value
              value={
                model.dataset?.name
                  ? `${model.dataset.name} v${model.dataset.version ?? "?"}`
                  : null
              }
            />
          </Row>
          <Row label="Dilatih">
            <Value value={formatDateTime(model.trained_at)} />
          </Row>
          <Row label="Periode test">
            <Value
              value={
                model.test_period?.start
                  ? `${formatDate(model.test_period.start)} – ${formatDate(model.test_period.end)}`
                  : null
              }
            />
          </Row>
          <Row label="MdAPE (test)">
            <Value value={formatPercent(m?.mdape)} />
          </Row>
          <Row label="RMSLE (test)">
            <Value value={formatDecimal(m?.rmsle)} />
          </Row>
          <Row label="MAE (test)">
            <Value
              value={formatNumber(
                m?.mae === null || m?.mae === undefined ? null : Math.round(m.mae),
              )}
              suffix="kopi"
            />
          </Row>
          <Row label="Album di test set">
            <Value value={formatNumber(m?.n)} />
          </Row>
        </dl>
      )}
    </Card>
  );
}
