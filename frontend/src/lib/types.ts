// Mirrors backend/app/schemas/api.py (API contract: docs/API_SPECIFICATION.md).

export type DataStatus = "VALID" | "STALE" | "EXPIRED" | "UNAVAILABLE";
export type YouTubeIntegrationStatus = "ENABLED" | "DISABLED_PENDING_COMPLIANCE";

export interface ApiErrorBody {
  error: { code: string; message: string; details: unknown };
}

export interface ArtistRef {
  id: string;
  name: string;
  artist_type?: string | null;
}

export interface AlbumSummary {
  id: string;
  title: string;
  /** MusicBrainz release-group disambiguation (e.g. "Japanese version"); not part of the title. */
  title_disambiguation?: string | null;
  artist: ArtistRef;
  release_type: string | null;
  release_date: string | null;
  track_count: number | null;
  cover_image_url: string | null;
  cover_image_source?: "cover_art_archive" | "spotify" | "other" | null;
  spotify_url?: string | null;
  musicbrainz_url?: string | null;
  catalog_synced_at?: string | null;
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
  /** MusicBrainz release-group disambiguation (e.g. "Japanese version"); not part of the title. */
  title_disambiguation?: string | null;
  artist: ArtistRef;
  release_type: string | null;
  release_date: string | null;
  track_count: number | null;
  /** Sum of MusicBrainz track durations; null unless every track has a known duration. */
  total_duration_ms?: number | null;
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

export interface AlbumSong {
  id: string;
  track_number: number;
  title: string;
  duration_ms: number | null;
  is_title_track: boolean | null;
}

export interface AlbumDetail extends AlbumComparisonItem {
  songs: AlbumSong[];
  album_videos: { id: string; youtube_video_id: string; video_role: string }[];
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
    data_readiness?: RankingDataReadiness | null;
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

// -- Stage 4: sales prediction (backend/app/schemas/prediction.py) ----------------------------
export type Horizon = "7d" | "30d";

export interface ModelMetrics {
  n: number | null;
  mae: number | null;
  rmse: number | null;
  r2: number | null;
  rmsle: number | null;
  r2_log: number | null;
  /** Fraction (0.25 = 25%). */
  mape: number | null;
  /** Fraction (0.25 = 25%). */
  mdape: number | null;
}

export interface Period {
  start: string | null;
  end: string | null;
}

export interface ModelInfo {
  horizon: Horizon;
  status: "AVAILABLE" | "UNAVAILABLE";
  reason_code: string | null;
  message: string | null;
  model_version: string | null;
  artifact_label: string | null;
  algorithm: string | null;
  trained_at: string | null;
  loaded_at: string | null;
  target_source: string | null;
  target_definition: string | null;
  dataset: { name: string | null; version: string | null; license: string | null } | null;
  test_period: Period | null;
  test_metrics: ModelMetrics | null;
  residual_log_quantiles: Record<string, number> | null;
}

export interface ModelsStatusResponse {
  feature_status: "AVAILABLE" | "PARTIAL" | "UNAVAILABLE";
  models: ModelInfo[];
  disclaimer: string;
  limitations: string[];
  checked_at: string;
}

export interface HorizonPrediction {
  horizon: Horizon;
  status: "OK" | "MODEL_UNAVAILABLE" | "INSUFFICIENT_DATA";
  target_window: Period | null;
  estimated_sales: number | null;
  estimate_range: { lower: number; upper: number; method: string } | null;
  model_version: string | null;
  target_source: string | null;
  reason_code: string | null;
  message: string | null;
  missing_inputs: string[];
  missing_optional_inputs: string[];
  inputs: Record<string, number | string | null> | null;
}

export interface SalesPredictionResponse {
  album: {
    id: string;
    title: string;
    artist: ArtistRef;
    release_type: string | null;
    release_date: string | null;
  };
  predicted_at: string;
  results: HorizonPrediction[];
  disclaimer: string;
  limitations: string[];
}

// -- K-pop group catalog ---------------------------------------------------------------------
export type Generation = "gen3" | "gen4" | "gen5";
export type GroupCategory = "boy_group" | "girl_group" | "coed_group";

/** disbanded = MusicBrainz records an end; no_end_recorded = no end recorded (active or hiatus). */
export type GroupStatus = "disbanded" | "no_end_recorded" | "unknown";

export interface FieldProvenance {
  verification: "SOURCE_REPORTED" | "INFERRED" | "MISSING";
  source: string | null;
}

export interface LabelRelation {
  name: string;
  musicbrainz_label_id: string;
  musicbrainz_url: string;
  relation_type: string;
  begin: string | null;
  end: string | null;
  relation_status: "current" | "former";
}

export interface GroupSummary {
  id: string;
  name: string;
  aliases: string[];
  generation: Generation | null;
  group_category: GroupCategory | null;
  debut_year: number | null;
  country: string | null;
  /** Current MusicBrainz recording-contract labels; a label is not necessarily the agency. */
  current_labels: string[];
  status: GroupStatus;
  provenance: Partial<Record<string, FieldProvenance>>;
  image_url: string | null;
  current_member_count: number;
  spotify_artist_id: string | null;
  youtube_channel_id: string | null;
  latest_album_cover_url?: string | null;
}

export interface PaginatedGroups extends Paginated<GroupSummary> {
  generation_note: string;
  source_note: string;
  metadata_note: string;
}

export interface GroupMember {
  artist_id: string;
  name: string;
  musicbrainz_id: string | null;
  begin: string | null;
  end: string | null;
  membership_status: "current" | "former";
  attributes: string[];
}

export interface YouTubeChannelLink {
  channel_id: string;
  url: string;
  source: string;
  verification: string;
  note: string;
}

export interface GroupDetail extends GroupSummary {
  disambiguation: string | null;
  debut_date: string | null;
  members: GroupMember[];
  label_relations: LabelRelation[];
  metadata_note: string;
  album_count: number;
  spotify: {
    artist_id: string;
    url: string;
    image_url: string | null;
    synced_at: string | null;
  } | null;
  youtube: YouTubeChannelLink | null;
  sources: {
    catalog: string;
    musicbrainz_url: string | null;
    official_url: string | null;
    catalog_synced_at: string | null;
  };
  updated_at: string;
  generation_note: string;
  source_note: string;
}

export interface YouTubeVideo {
  video_id: string;
  title: string | null;
  published_at: string | null;
  thumbnail_url: string | null;
  url: string;
  view_count: number | null;
  like_count: number | null;
  comment_count: number | null;
}

export interface GroupYouTubeResponse {
  status:
    | "DISABLED_PENDING_COMPLIANCE"
    | "NOT_CONFIGURED"
    | "NO_CHANNEL"
    | "CHANNEL_NOT_FOUND"
    | "QUOTA_EXCEEDED"
    | "UNAVAILABLE"
    | "OK";
  channel: YouTubeChannelLink | null;
  channel_title: string | null;
  videos: YouTubeVideo[];
  videos_note: string;
  fetched_at: string | null;
  cached_until: string | null;
  disclaimer: string;
  attribution: string;
}

export type RankingBlockingReason =
  | "RANKING_DECISIONS_PENDING"
  | "SCHEDULER_JOB_DISABLED"
  | "SPOTIFY_NOT_CONFIGURED"
  | "NO_VALID_SPOTIFY_METRICS"
  | "YOUTUBE_PENDING_COMPLIANCE"
  | "NO_COMPLETE_DATA"
  | "NOT_CALCULATED";

/** Real database counts for the requested period (see backend `RankingDataReadiness`). */
export interface RankingDataReadiness {
  albums_total: number;
  albums_spotify_linked: number;
  albums_with_valid_spotify: number;
  albums_with_youtube_metrics: number;
  albums_with_both_sources: number;
  albums_with_one_source: number;
  albums_with_primary_video: number;
  ranking_runs_total: number;
  latest_available_period: string | null;
  spotify_configured: boolean;
  last_spotify_snapshot_at: string | null;
  scheduler_job_enabled: boolean;
  blocking_reasons: RankingBlockingReason[];
}
