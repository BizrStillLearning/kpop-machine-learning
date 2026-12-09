// Test-only fixtures. Names/IDs are synthetic and never shipped as production data.
import { vi } from "vitest";

import type {
  AlbumComparisonItem,
  AlbumSummary,
  MonthlyRankingResponse,
  Paginated,
  RankingItem,
} from "@/lib/types";

export const ids = {
  a: "11111111-1111-4111-8111-111111111111",
  b: "22222222-2222-4222-8222-222222222222",
  c: "33333333-3333-4333-8333-333333333333",
  d: "44444444-4444-4444-8444-444444444444",
  e: "55555555-5555-4555-8555-555555555555",
};

export function summary(
  id: string,
  title: string,
  extra: Partial<AlbumSummary> = {},
): AlbumSummary {
  return {
    id,
    title,
    artist: { id: `art-${id}`, name: `Artist ${title}` },
    release_type: "ep",
    release_date: "2025-06-01",
    track_count: 6,
    cover_image_url: null,
    spotify_popularity: 50,
    ...extra,
  };
}

export function comparisonItem(
  id: string,
  title: string,
  popularity: number | null,
  extra: Partial<AlbumComparisonItem> = {},
): AlbumComparisonItem {
  return {
    id,
    title,
    artist: { id: `art-${id}`, name: `Artist ${title}` },
    release_type: "ep",
    release_date: "2025-06-01",
    track_count: 6,
    cover_image_url: null,
    source_ids: {
      musicbrainz_release_group_id: id,
      musicbrainz_release_id: id,
      spotify_album_id: null,
    },
    metadata_last_updated_at: "2026-12-01T00:00:00Z",
    spotify_metrics: {
      source: "Spotify Web API",
      popularity,
      artist_followers: popularity === null ? null : 1000,
      data_status: popularity === null ? "UNAVAILABLE" : "VALID",
      snapshot_date: popularity === null ? null : "2026-12-08",
      last_updated_at: popularity === null ? null : "2026-12-08T03:00:00Z",
      disclaimer:
        "Spotify popularity is an algorithmic 0–100 indicator, not an actual stream count.",
    },
    youtube_metrics: {
      source: "YouTube Data API v3",
      integration_status: "DISABLED_PENDING_COMPLIANCE",
      youtube_video_id: null,
      view_count: null,
      like_count: null,
      comment_count: null,
      data_status: "UNAVAILABLE",
      last_updated_at: null,
      disclaimer: "YouTube metrics are video engagement counts, not physical album sales.",
      note: "YouTube integration is disabled while the compliance review is pending.",
    },
    ...extra,
  };
}

export function page<T>(items: T[], extra: Partial<Paginated<T>> = {}): Paginated<T> {
  return {
    page: 1,
    limit: 20,
    total_items: items.length,
    total_pages: items.length ? 1 : 0,
    items,
    ...extra,
  };
}

export function rankingItem(
  rank: number,
  album: AlbumSummary,
  type: "COMPLETE" | "PARTIAL_SCORE",
  sp: number | null,
  yt: number | null,
): RankingItem {
  return {
    rank_position: rank,
    score_type: type,
    composite_score: type === "COMPLETE" ? ((sp ?? 0) + (yt ?? 0)) / 2 : (sp ?? yt ?? 0),
    spotify_percentile: sp,
    youtube_percentile: yt,
    effective_weights:
      type === "COMPLETE" ? { spotify: 0.5, youtube: 0.5 } : { spotify: 1, youtube: 0 },
    available_sources: [
      ...(sp !== null ? ["spotify" as const] : []),
      ...(yt !== null ? ["youtube" as const] : []),
    ],
    album,
  };
}

export function rankingResponse(
  extra: Partial<MonthlyRankingResponse> = {},
): MonthlyRankingResponse {
  return {
    ranking_identity: "Digital Popularity / Engagement Ranking (Not Physical Sales)",
    period_month: "2026-12",
    ranking_run: null,
    methodology: {
      weights: { spotify: 0.5, youtube: 0.5 },
      normalization: "Percentile Rank (higher value = higher score, 0–100)",
      missing_data_policy: "Complete Data Default ...",
      youtube_metric: "Change in views between snapshots within the period (not cumulative views).",
      spotify_metric: "Spotify popularity is not a stream count.",
      sources: ["Spotify Web API", "YouTube Data API v3"],
    },
    availability: {
      youtube_integration: "DISABLED_PENDING_COMPLIANCE",
      ranking_engine: "BLOCKED_PENDING_DECISIONS",
      pending_decisions: ["RANKING_TIE_METHOD (tie handling)"],
      notes: ["YouTube integration is disabled while the compliance review is pending."],
    },
    main_ranking: page([]),
    partial_ranking: null,
    ...extra,
  };
}

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

type Route = (url: URL, init?: RequestInit) => Response | Promise<Response>;

/** Stub global fetch with a router; returns the mock for call assertions. */
export function mockFetch(route: Route) {
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) =>
    route(new URL(typeof input === "string" ? input : input.toString()), init),
  );
  vi.stubGlobal("fetch", fn);
  return fn;
}
