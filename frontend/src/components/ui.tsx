import type { ReactNode } from "react";

import type { DataStatus } from "@/lib/types";
import { MISSING_LABEL } from "@/lib/format";

export function cx(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(" ");
}

export function Card({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <section className={cx("rounded-xl border border-slate-200 bg-white shadow-sm", className)}>
      {children}
    </section>
  );
}

type Tone = "neutral" | "brand" | "success" | "warning" | "muted" | "danger";
const TONES: Record<Tone, string> = {
  neutral: "bg-slate-100 text-slate-700 ring-slate-200",
  brand: "bg-brand-50 text-brand-700 ring-brand-100",
  success: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  warning: "bg-amber-50 text-amber-800 ring-amber-200",
  muted: "bg-slate-50 text-slate-500 ring-slate-200",
  danger: "bg-rose-50 text-rose-700 ring-rose-200",
};

export function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: Tone }) {
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset whitespace-nowrap",
        TONES[tone],
      )}
    >
      {children}
    </span>
  );
}

const STATUS_META: Record<DataStatus, { label: string; tone: Tone }> = {
  VALID: { label: "Valid", tone: "success" },
  STALE: { label: "Kedaluwarsa (stale)", tone: "warning" },
  EXPIRED: { label: "Expired", tone: "muted" },
  UNAVAILABLE: { label: "Tidak tersedia", tone: "muted" },
};

export function DataStatusBadge({ status }: { status: DataStatus }) {
  const meta = STATUS_META[status];
  return <Badge tone={meta.tone}>{meta.label}</Badge>;
}

/** Explicit rendering for missing values — never shown as 0. */
export function Missing({ label = MISSING_LABEL }: { label?: string }) {
  return <span className="text-sm italic text-slate-400">{label}</span>;
}

export function Value({ value, suffix }: { value: string | null; suffix?: string }) {
  if (value === null) return <Missing />;
  return (
    <span className="tabular-nums">
      {value}
      {suffix ? <span className="text-slate-500"> {suffix}</span> : null}
    </span>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cx("animate-pulse rounded-md bg-slate-200", className)} />;
}

export function LoadingRows({ rows = 4, label }: { rows?: number; label: string }) {
  return (
    <div role="status" aria-live="polite" aria-label={label} className="space-y-3">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="flex items-center gap-3">
          <Skeleton className="h-12 w-12 shrink-0" />
          <div className="flex-1 space-y-2">
            <Skeleton className="h-3 w-2/3" />
            <Skeleton className="h-3 w-1/3" />
          </div>
        </div>
      ))}
      <span className="sr-only">{label}</span>
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-10 text-center">
      <p className="font-medium text-slate-800">{title}</p>
      {children ? (
        <div className="mx-auto mt-2 max-w-prose text-sm text-slate-500">{children}</div>
      ) : null}
    </div>
  );
}

export function ErrorState({
  title = "Terjadi kesalahan",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm">
      <p className="font-medium text-rose-800">{title}</p>
      <p className="mt-1 text-rose-700">{message}</p>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 rounded-md bg-white px-3 py-1.5 font-medium text-rose-700 ring-1 ring-rose-200 hover:bg-rose-100"
        >
          Coba lagi
        </button>
      ) : null}
    </div>
  );
}

export function Notice({
  tone = "info",
  title,
  children,
}: {
  tone?: "info" | "warning";
  title: string;
  children?: ReactNode;
}) {
  const styles =
    tone === "warning"
      ? "border-amber-200 bg-amber-50 text-amber-900"
      : "border-sky-200 bg-sky-50 text-sky-900";
  return (
    <div role="note" className={cx("rounded-xl border px-4 py-3 text-sm", styles)}>
      <p className="font-medium">{title}</p>
      {children ? <div className="mt-1 space-y-1 opacity-90">{children}</div> : null}
    </div>
  );
}

export function AlbumCover({
  src,
  title,
  size = "md",
}: {
  src: string | null;
  title: string;
  size?: "sm" | "md" | "lg";
}) {
  const dims = { sm: "h-12 w-12", md: "h-16 w-16", lg: "h-28 w-28 sm:h-32 sm:w-32" }[size];
  if (!src) {
    return (
      <div
        role="img"
        aria-label={`Cover ${title} tidak tersedia`}
        className={cx(
          dims,
          "flex shrink-0 items-center justify-center rounded-lg bg-slate-100 text-center text-[10px] leading-tight text-slate-400",
        )}
      >
        No cover
      </div>
    );
  }
  return (
    // External CDN covers (Spotify): plain <img> avoids proxying third-party images.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={src}
      alt={`Cover ${title}`}
      loading="lazy"
      className={cx(dims, "shrink-0 rounded-lg bg-slate-100 object-cover")}
    />
  );
}

/** Horizontal 0–100 bar. Missing values render an explicit label instead of an empty bar. */
export function ScoreBar({
  value,
  label,
  max = 100,
}: {
  value: number | null;
  label: string;
  max?: number;
}) {
  if (value === null) return <Missing />;
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  return (
    <div className="flex items-center gap-2">
      <div
        className="h-2 w-full min-w-16 overflow-hidden rounded-full bg-slate-100"
        role="meter"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={max}
        aria-valuenow={value}
      >
        <div className="h-full rounded-full bg-brand-500" style={{ width: `${pct}%` }} />
      </div>
      <span className="w-10 text-right text-sm tabular-nums text-slate-700">{value}</span>
    </div>
  );
}
