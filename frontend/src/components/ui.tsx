import Link from "next/link";
import type { ReactNode } from "react";

import type { DataStatus } from "@/lib/types";
import { MISSING_LABEL } from "@/lib/format";

export function cx(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(" ");
}

export function Card({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <section
      className={cx("rounded-2xl border border-slate-200/80 bg-white shadow-card", className)}
    >
      {children}
    </section>
  );
}

type Tone = "neutral" | "brand" | "accent" | "success" | "warning" | "muted" | "danger";
const TONES: Record<Tone, string> = {
  neutral: "bg-slate-100 text-slate-700 ring-slate-200",
  brand: "bg-brand-50 text-brand-700 ring-brand-200",
  accent: "bg-accent-50 text-accent-700 ring-accent-100",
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
    <div className="rounded-2xl border border-dashed border-brand-200 bg-white px-6 py-12 text-center">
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
    <div role="alert" className="rounded-2xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm">
      <p className="font-medium text-rose-800">{title}</p>
      <p className="mt-1 text-rose-700">{message}</p>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 min-h-11 rounded-full bg-white px-4 py-2 font-medium text-rose-700 ring-1 ring-rose-200 hover:bg-rose-100"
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
      : "border-brand-200 bg-brand-50 text-brand-900";
  return (
    <div role="note" className={cx("rounded-2xl border px-4 py-3 text-sm", styles)}>
      <p className="font-medium">{title}</p>
      {children ? <div className="mt-1 space-y-1 opacity-90">{children}</div> : null}
    </div>
  );
}

export { AlbumCover } from "./album-cover";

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
        <div
          className="h-full rounded-full bg-gradient-to-r from-brand-500 to-accent-500"
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="w-10 text-right text-sm tabular-nums text-slate-700">{value}</span>
    </div>
  );
}

/** Shared form-control styles (visible label above, 44px touch height). */
export const fieldClass =
  "mt-1 block min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-base text-ink shadow-sm placeholder:text-slate-400 focus:border-brand-500 focus:outline-none sm:text-sm";
export const labelClass = "block text-sm font-medium text-slate-700";

export function PageHeader({
  eyebrow,
  title,
  children,
  actions,
}: {
  eyebrow?: string;
  title: string;
  children?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-3xl">
        {eyebrow ? (
          <p className="text-sm font-semibold uppercase tracking-wider text-accent-700">
            {eyebrow}
          </p>
        ) : null}
        <h1 className="mt-1 font-display text-3xl tracking-wide text-ink sm:text-4xl">{title}</h1>
        {children ? (
          <div className="mt-2 text-base leading-relaxed text-slate-600">{children}</div>
        ) : null}
      </div>
      {actions}
    </header>
  );
}

export function SectionHeader({
  title,
  href,
  linkLabel = "Lihat semua",
  children,
}: {
  title: string;
  href?: string;
  linkLabel?: string;
  children?: ReactNode;
}) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
      <div>
        <h2 className="font-display text-2xl tracking-wide text-ink">{title}</h2>
        {children ? <p className="mt-1 text-sm text-slate-600">{children}</p> : null}
      </div>
      {href ? (
        <Link
          href={href}
          className="rounded-full px-3 py-2 text-sm font-semibold text-brand-700 hover:bg-brand-50"
        >
          {linkLabel} <span aria-hidden>→</span>
        </Link>
      ) : null}
    </div>
  );
}

export function ButtonLink({
  href,
  children,
  variant = "primary",
}: {
  href: string;
  children: ReactNode;
  variant?: "primary" | "secondary" | "ghost";
}) {
  const styles = {
    primary: "bg-brand-500 text-white hover:bg-brand-600",
    secondary: "bg-white text-ink hover:bg-brand-50",
    ghost: "text-white ring-1 ring-white/40 hover:bg-white/10",
  }[variant];
  return (
    <Link
      href={href}
      className={cx(
        "inline-flex min-h-11 items-center justify-center rounded-full px-5 py-2.5 text-sm font-semibold shadow-sm transition-colors",
        styles,
      )}
    >
      {children}
    </Link>
  );
}

export function Pagination({
  page,
  totalPages,
  onPage,
}: {
  page: number;
  totalPages: number;
  onPage: (page: number) => void;
}) {
  if (totalPages <= 1) return null;
  const btn =
    "min-h-11 rounded-full bg-white px-4 py-2 font-medium text-ink ring-1 ring-slate-300 hover:ring-brand-500 disabled:cursor-not-allowed disabled:opacity-40";
  return (
    <nav aria-label="Halaman" className="flex items-center justify-center gap-3 text-sm">
      <button type="button" disabled={page <= 1} onClick={() => onPage(page - 1)} className={btn}>
        Sebelumnya
      </button>
      <span className="tabular-nums text-slate-600">
        Halaman {page} dari {totalPages}
      </span>
      <button
        type="button"
        disabled={page >= totalPages}
        onClick={() => onPage(page + 1)}
        className={btn}
      >
        Berikutnya
      </button>
    </nav>
  );
}

/** Grid placeholder that reserves the same space as the loaded cards (no layout shift). */
export function CardGridSkeleton({ count = 8, label }: { count?: number; label: string }) {
  return (
    <div role="status" aria-label={label}>
      <ul className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
        {Array.from({ length: count }, (_, i) => (
          <li key={i} className="space-y-2">
            <div
              aria-hidden
              className="aspect-square w-full animate-pulse rounded-2xl bg-slate-200"
            />
            <Skeleton className="h-4 w-3/4" />
            <Skeleton className="h-3 w-1/2" />
          </li>
        ))}
      </ul>
      <span className="sr-only">{label}</span>
    </div>
  );
}
