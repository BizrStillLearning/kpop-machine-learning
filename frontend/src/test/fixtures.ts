// Test-only fixtures. Names/IDs are synthetic and never shipped as production data.
import { vi } from "vitest";

import type {
  AlbumComparisonItem,
  AlbumSummary,
  Horizon,
  HorizonPrediction,
  ModelInfo,
  ModelsStatusResponse,
  MonthlyRankingResponse,
  Paginated,
  RankingItem,
  SalesPredictionResponse,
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

// -- Stage 4 prediction fixtures (SYNTHETIC; shapes only, values are not model results) --------
export function modelInfo(horizon: Horizon, available: boolean): ModelInfo {
  const base: ModelInfo = {
    horizon,
    status: available ? "AVAILABLE" : "UNAVAILABLE",
    reason_code: available ? null : "NOT_CONFIGURED",
    message: available ? null : "No approved model artifact is configured for this horizon.",
    model_version: null,
    artifact_label: null,
    algorithm: null,
    trained_at: null,
    loaded_at: null,
    target_source: null,
    target_definition: null,
    dataset: null,
    test_period: null,
    test_metrics: null,
    residual_log_quantiles: null,
  };
  if (!available) return base;
  return {
    ...base,
    model_version: `research-test-${horizon}`,
    artifact_label: "RESEARCH_ONLY",
    algorithm: "ridge",
    trained_at: "2026-12-01T00:00:00Z",
    loaded_at: "2026-12-09T00:00:00Z",
    target_source: "hanteo",
    target_definition: "TEST",
    dataset: { name: "test-fixture", version: "0", license: "SYNTHETIC-TEST-FIXTURE" },
    test_period: { start: "2025-01-01", end: "2025-06-30" },
    test_metrics: {
      n: 40,
      mae: 1234.4,
      rmse: 2000,
      r2: 0.5,
      rmsle: 0.4321,
      r2_log: 0.6,
      mape: 0.3,
      mdape: 0.25,
    },
    residual_log_quantiles: { log_p10: -0.5, log_p50: 0, log_p90: 0.5 },
  };
}

export function modelsStatus(available: [boolean, boolean]): ModelsStatusResponse {
  const n = available.filter(Boolean).length;
  return {
    feature_status: n === 2 ? "AVAILABLE" : n === 1 ? "PARTIAL" : "UNAVAILABLE",
    models: [modelInfo("7d", available[0]), modelInfo("30d", available[1])],
    disclaimer: "Model estimate ... It is not an actual sales figure.",
    limitations: ["Limitation A", "Limitation B"],
    checked_at: "2026-12-09T00:00:00Z",
  };
}

export function predictionResponse(
  album: AlbumSummary,
  results: Partial<HorizonPrediction>[],
): SalesPredictionResponse {
  return {
    album: {
      id: album.id,
      title: album.title,
      artist: album.artist,
      release_type: album.release_type,
      release_date: album.release_date,
    },
    predicted_at: "2026-12-09T10:00:00Z",
    results: results.map((r) => ({
      horizon: "7d",
      status: "OK",
      target_window: { start: "2025-06-01", end: "2025-06-07" },
      estimated_sales: null,
      estimate_range: null,
      model_version: null,
      target_source: "hanteo",
      reason_code: null,
      message: null,
      missing_inputs: [],
      missing_optional_inputs: [],
      inputs: null,
      ...r,
    })),
    disclaimer: "Model estimate ... It is not an actual sales figure.",
    limitations: ["Limitation A"],
  };
}
