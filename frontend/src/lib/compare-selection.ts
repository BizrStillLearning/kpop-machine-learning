// Client-side selection rules for Album Comparison. These mirror the backend contract
// (2–4 unique UUIDs) purely for UX feedback; the backend remains the source of truth and
// re-validates every request.

export const MIN_COMPARE = 2;
export const MAX_COMPARE = 4;

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function isUuid(value: string): boolean {
  return UUID_RE.test(value);
}

export type AddResult =
  | { ok: true; ids: string[] }
  | { ok: false; reason: "duplicate" | "full" | "invalid"; ids: string[] };

export function addId(ids: string[], id: string): AddResult {
  if (!isUuid(id)) return { ok: false, reason: "invalid", ids };
  const normalized = id.toLowerCase();
  if (ids.includes(normalized)) return { ok: false, reason: "duplicate", ids };
  if (ids.length >= MAX_COMPARE) return { ok: false, reason: "full", ids };
  return { ok: true, ids: [...ids, normalized] };
}

export function removeId(ids: string[], id: string): string[] {
  return ids.filter((x) => x !== id.toLowerCase());
}

export function canCompare(ids: string[]): boolean {
  return ids.length >= MIN_COMPARE && ids.length <= MAX_COMPARE;
}

/** Parse the shareable `?ids=a,b,c` value: keeps valid unique UUIDs (max 4), reports the rest. */
export function parseIdsParam(raw: string | null): { ids: string[]; rejected: string[] } {
  const ids: string[] = [];
  const rejected: string[] = [];
  for (const part of (raw ?? "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean)) {
    const result = addId(ids, part);
    if (result.ok) ids.splice(0, ids.length, ...result.ids);
    else rejected.push(part);
  }
  return { ids, rejected };
}

export function serializeIds(ids: string[]): string {
  return ids.join(",");
}
