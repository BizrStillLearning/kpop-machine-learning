import { afterEach, describe, expect, it, vi } from "vitest";

import { ids, jsonResponse, mockFetch } from "@/test/fixtures";

import { api, ApiError } from "./api";
import { addId, canCompare, MAX_COMPARE, parseIdsParam, removeId } from "./compare-selection";
import { formatDate, formatDuration, formatNumber, formatScore } from "./format";

afterEach(() => vi.unstubAllGlobals());

describe("compare selection", () => {
  it("adds unique valid ids up to the maximum", () => {
    let list: string[] = [];
    for (const id of [ids.a, ids.b, ids.c, ids.d]) {
      const r = addId(list, id);
      expect(r.ok).toBe(true);
      list = r.ids;
    }
    expect(list).toHaveLength(MAX_COMPARE);
    expect(addId(list, ids.e)).toMatchObject({ ok: false, reason: "full" });
  });

  it("rejects duplicates (case-insensitive) and invalid UUIDs", () => {
    const list = [ids.a];
    expect(addId(list, ids.a.toUpperCase())).toMatchObject({ ok: false, reason: "duplicate" });
    expect(addId(list, "not-a-uuid")).toMatchObject({ ok: false, reason: "invalid" });
  });

  it("removes ids and checks compare bounds", () => {
    expect(removeId([ids.a, ids.b], ids.a)).toEqual([ids.b]);
    expect(canCompare([ids.a])).toBe(false);
    expect(canCompare([ids.a, ids.b])).toBe(true);
    expect(canCompare([ids.a, ids.b, ids.c, ids.d, ids.e])).toBe(false);
  });

  it("parses shareable ids param, rejecting invalid/duplicate/overflow", () => {
    const raw = [ids.a, "bad", ids.a, ids.b, ids.c, ids.d, ids.e].join(",");
    const { ids: parsed, rejected } = parseIdsParam(raw);
    expect(parsed).toEqual([ids.a, ids.b, ids.c, ids.d]);
    expect(rejected).toEqual(["bad", ids.a, ids.e]);
    expect(parseIdsParam(null)).toEqual({ ids: [], rejected: [] });
  });
});

describe("format", () => {
  it("keeps missing values null instead of 0", () => {
    expect(formatNumber(null)).toBeNull();
    expect(formatNumber(0)).toBe("0");
    expect(formatScore(undefined)).toBeNull();
    expect(formatDate(null)).toBeNull();
    expect(formatDate("2025-06-01")).toContain("2025");
  });

  it("formats durations and keeps unknown durations missing", () => {
    expect(formatDuration(null)).toBeNull();
    expect(formatDuration(195_400)).toBe("3:15");
    expect(formatDuration(3_725_000)).toBe("1:02:05");
  });
});

describe("api client", () => {
  it("builds list query strings and returns data", async () => {
    const fetchMock = mockFetch(() =>
      jsonResponse({ page: 1, limit: 8, total_items: 0, total_pages: 0, items: [] }),
    );
    await api.listAlbums({ search: "abc", limit: 8 });
    const url = new URL(String(fetchMock.mock.calls[0]?.[0]));
    expect(url.pathname).toBe("/api/v1/albums");
    expect(url.searchParams.get("search")).toBe("abc");
    expect(url.searchParams.get("limit")).toBe("8");
  });

  it("posts compare body as JSON", async () => {
    const fetchMock = mockFetch(() =>
      jsonResponse({ albums: [], generated_at: "2026-12-09T00:00:00Z" }),
    );
    await api.compareAlbums([ids.a, ids.b]);
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(init.method).toBe("POST");
    expect(JSON.parse(String(init.body))).toEqual({ album_ids: [ids.a, ids.b] });
  });

  it("maps the standard error envelope to ApiError with missing ids", async () => {
    mockFetch(() =>
      jsonResponse(
        {
          error: { code: "NOT_FOUND", message: "missing", details: { missing_album_ids: [ids.c] } },
        },
        404,
      ),
    );
    const err = await api.compareAlbums([ids.a, ids.c]).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).code).toBe("NOT_FOUND");
    expect((err as ApiError).missingAlbumIds).toEqual([ids.c]);
  });

  it("handles non-JSON errors and network failures", async () => {
    mockFetch(() => new Response("<html>bad gateway</html>", { status: 502 }));
    await expect(api.health()).rejects.toMatchObject({ code: "HTTP_ERROR", status: 502 });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Promise.reject(new TypeError("Failed to fetch"))),
    );
    await expect(api.health()).rejects.toMatchObject({ code: "NETWORK_ERROR" });
  });
});
