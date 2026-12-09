"use client";

import { api } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useApi } from "@/lib/use-api";

import { Badge, Card, ErrorState, Missing, Skeleton } from "./ui";

const SOURCES = [
  ["musicbrainz", "MusicBrainz"],
  ["spotify", "Spotify"],
  ["youtube", "YouTube"],
] as const;

export function SystemStatus() {
  const health = useApi("health", (signal) => api.health(signal));
  const data = health.data;

  return (
    <Card className="p-4 sm:p-5">
      <h2 className="text-sm font-semibold text-slate-900">Status data</h2>
      {health.status === "error" ? (
        <div className="mt-3">
          <ErrorState
            title="Backend tidak dapat dihubungi"
            message={health.error.message}
            onRetry={health.reload}
          />
        </div>
      ) : !data ? (
        <div className="mt-3 space-y-2" role="status" aria-label="Memuat status">
          <Skeleton className="h-4 w-1/2" />
          <Skeleton className="h-4 w-2/3" />
        </div>
      ) : (
        <ul className="mt-3 divide-y divide-slate-100 text-sm">
          {SOURCES.map(([key, label]) => {
            const integration = data.integrations[key];
            const last = data.last_successful_ingestion_at?.[key] ?? null;
            const disabled = integration?.startsWith("DISABLED");
            return (
              <li key={key} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span className="font-medium text-slate-700">{label}</span>
                <span className="flex items-center gap-2 text-xs text-slate-500">
                  {disabled ? (
                    <Badge tone="muted">Dinonaktifkan (compliance pending)</Badge>
                  ) : last ? (
                    <>Ingestion terakhir: {formatDateTime(last)}</>
                  ) : (
                    <Missing label="Belum ada ingestion" />
                  )}
                </span>
              </li>
            );
          })}
          <li className="flex items-center justify-between py-2">
            <span className="font-medium text-slate-700">Database</span>
            <Badge tone={data.database.status === "ok" ? "success" : "danger"}>
              {data.database.status === "ok" ? "Terhubung" : "Tidak tersedia"}
            </Badge>
          </li>
        </ul>
      )}
    </Card>
  );
}
