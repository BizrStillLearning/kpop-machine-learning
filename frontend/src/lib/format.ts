export const MISSING_LABEL = "Data Tidak Tersedia";

const numberFmt = new Intl.NumberFormat("id-ID");
const dateFmt = new Intl.DateTimeFormat("id-ID", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});
const dateTimeFmt = new Intl.DateTimeFormat("id-ID", {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "UTC",
  timeZoneName: "short",
});
const monthFmt = new Intl.DateTimeFormat("id-ID", {
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});

/** Format a number; null/undefined stays explicitly missing (never 0). */
export function formatNumber(value: number | null | undefined): string | null {
  return value === null || value === undefined ? null : numberFmt.format(value);
}

export function formatDate(iso: string | null | undefined): string | null {
  if (!iso) return null;
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso);
  return Number.isNaN(d.getTime()) ? null : dateFmt.format(d);
}

export function formatDateTime(iso: string | null | undefined): string | null {
  if (!iso) return null;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? null : dateTimeFmt.format(d);
}

export function formatMonth(period: string): string {
  const d = new Date(`${period}-01T00:00:00Z`);
  return Number.isNaN(d.getTime()) ? period : monthFmt.format(d);
}

export function formatScore(value: number | null | undefined): string | null {
  return value === null || value === undefined ? null : value.toFixed(1);
}

export function currentMonth(now: Date = new Date()): string {
  return `${now.getUTCFullYear()}-${String(now.getUTCMonth() + 1).padStart(2, "0")}`;
}

export const RELEASE_TYPE_LABEL: Record<string, string> = {
  album: "Album",
  ep: "EP / Mini Album",
  single: "Single",
};

export const GENERATION_LABEL: Record<string, string> = {
  gen3: "Gen 3",
  gen4: "Gen 4",
  gen5: "Gen 5",
};

export const GROUP_CATEGORY_LABEL: Record<string, string> = {
  boy_group: "Boy group",
  girl_group: "Girl group",
  coed_group: "Co-ed group",
};

// MusicBrainz records disbandment but not activity or hiatus, so "no end" is never shown as "Aktif".
export const GROUP_STATUS_LABEL: Record<string, string> = {
  disbanded: "Bubar (menurut MusicBrainz)",
  no_end_recorded: "Tidak tercatat bubar",
  unknown: "Status tidak diketahui",
};
