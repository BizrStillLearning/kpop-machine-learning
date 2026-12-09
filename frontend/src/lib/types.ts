// Mirrors backend/app/schemas/api.py (API contract: docs/API_SPECIFICATION.md).

export type DataStatus = "VALID" | "STALE" | "EXPIRED" | "UNAVAILABLE";
export type YouTubeIntegrationStatus = "ENABLED" | "DISABLED_PENDING_COMPLIANCE";

export interface ApiErrorBody {
  error: { code: string; message: string; details: unknown };
}

export interface ArtistRef {
  id: string;
  name: string;
}

export interface AlbumSummary {
  id: string;
  title: string;
  artist: ArtistRef;
  release_type: string | null;
  release_date: string | null;
  track_count: number | null;
  cover_image_url: string | null;
  spotify_popularity: number | null;
}

export interface Paginated<T> {
  page: number;
  limit: number;
  total_items: number;
  total_pages: number;
  items: T[];
}

export interface SpotifyMetrics {
  source: string;
  popularity: number | null;
  artist_followers: number | null;
  data_status: DataStatus;
  snapshot_date: string | null;
  last_updated_at: string | null;
  disclaimer: string;
}

export interface YouTubeMetrics {
  source: string;
  integration_status: YouTubeIntegrationStatus;
  youtube_video_id: string | null;
  view_count: number | null;
  like_count: number | null;
  comment_count: number | null;
  data_status: DataStatus;
  last_updated_at: string | null;
  disclaimer: string;
  note: string | null;
}

export interface AlbumComparisonItem {
  id: string;
  title: string;
  artist: ArtistRef;
  release_type: string | null;
  release_date: string | null;
  track_count: number | null;
  cover_image_url: string | null;
  source_ids: {
    musicbrainz_release_group_id: string | null;
    musicbrainz_release_id: string | null;
    spotify_album_id: string | null;
  };
  metadata_last_updated_at: string;
  spotify_metrics: SpotifyMetrics;
  youtube_metrics: YouTubeMetrics;
}

export interface CompareResponse {
  albums: AlbumComparisonItem[];
  generated_at: string;
}

export interface RankingRun {
  id: string;
  period_month: string;
  ranking_status: "mtd" | "finalized";
  ranking_definition: string;
  weights_used: Record<string, number>;
  normalization_method: string;
  missing_data_policy: string;
  config_version: string;
  total_albums_evaluated: number | null;
  calculated_at: string;
}

export interface RankingItem {
  rank_position: number;
  score_type: "COMPLETE" | "PARTIAL_SCORE";
  composite_score: number;
  spotify_percentile: number | null;
  youtube_percentile: number | null;
  effective_weights: Record<string, number>;
  available_sources: ("spotify" | "youtube")[];
  album: AlbumSummary;
}

export interface MonthlyRankingResponse {
  ranking_identity: string;
  period_month: string;
  ranking_run: RankingRun | null;
  methodology: {
    weights: Record<string, number>;
    normalization: string;
    missing_data_policy: string;
    youtube_metric: string;
    spotify_metric: string;
    sources: string[];
  };
  availability: {
    youtube_integration: YouTubeIntegrationStatus;
    ranking_engine: "READY" | "BLOCKED_PENDING_DECISIONS";
    pending_decisions: string[];
    notes: string[];
  };
  main_ranking: Paginated<RankingItem>;
  partial_ranking: Paginated<RankingItem> | null;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  database: { status: "ok" | "unavailable" };
  last_successful_ingestion_at: Record<string, string | null> | null;
  integrations: Record<string, string>;
  checked_at: string;
}
