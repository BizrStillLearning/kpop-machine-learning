import type {
  GroupStatus,
  AlbumDetail,
  AlbumSummary,
  ApiErrorBody,
  CompareResponse,
  Generation,
  GroupCategory,
  GroupDetail,
  GroupYouTubeResponse,
  HealthResponse,
  Horizon,
  ModelsStatusResponse,
  MonthlyRankingResponse,
  Paginated,
  PaginatedGroups,
  SalesPredictionResponse,
} from "./types";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"
).replace(/\/$/, "");

/** Error carrying the backend's standard `{error: {code, message, details}}` envelope. */
export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
    public readonly details: unknown = null,
  ) {
    super(message);
    this.name = "ApiError";
  }

  /** IDs reported by `POST /albums/compare` when some albums do not exist. */
  get missingAlbumIds(): string[] {
    const d = this.details as { missing_album_ids?: unknown } | null;
    return Array.isArray(d?.missing_album_ids) ? (d.missing_album_ids as string[]) : [];
  }
}

function isErrorBody(value: unknown): value is ApiErrorBody {
  return (
    typeof value === "object" &&
    value !== null &&
    "error" in value &&
    typeof (value as ApiErrorBody).error?.code === "string"
  );
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { Accept: "application/json", ...(init?.headers ?? {}) },
    });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause;
    throw new ApiError(0, "NETWORK_ERROR", "Tidak dapat terhubung ke server API.");
  }
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  if (!response.ok) {
    if (isErrorBody(body)) {
      throw new ApiError(response.status, body.error.code, body.error.message, body.error.details);
    }
    throw new ApiError(
      response.status,
      "HTTP_ERROR",
      `Permintaan gagal (HTTP ${response.status}).`,
    );
  }
  if (body === null) {
    throw new ApiError(response.status, "INVALID_RESPONSE", "Respons server tidak valid.");
  }
  return body as T;
}

function query(params: Record<string, string | number | boolean | undefined | null>): string {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") qs.set(key, String(value));
  }
  const s = qs.toString();
  return s ? `?${s}` : "";
}

export interface ListAlbumsParams {
  search?: string;
  artist_id?: string;
  artist?: string;
  release_year?: number;
  release_type?: "album" | "ep" | "single" | "other";
  page?: number;
  limit?: number;
  sort_by?: "release_date" | "spotify_popularity";
  order?: "asc" | "desc";
}

export interface ListGroupsParams {
  search?: string;
  generation?: Generation;
  group_category?: GroupCategory;
  status?: GroupStatus;
  has_albums?: boolean;
  sort_by?: "name" | "debut_year";
  order?: "asc" | "desc";
  page?: number;
  limit?: number;
}

export const api = {
  health: (signal?: AbortSignal) => request<HealthResponse>("/api/v1/health", { signal }),

  listAlbums: (params: ListAlbumsParams, signal?: AbortSignal) =>
    request<Paginated<AlbumSummary>>(`/api/v1/albums${query({ ...params })}`, { signal }),

  getAlbum: (id: string, signal?: AbortSignal) =>
    request<AlbumDetail>(`/api/v1/albums/${encodeURIComponent(id)}`, { signal }),

  compareAlbums: (albumIds: string[], signal?: AbortSignal) =>
    request<CompareResponse>("/api/v1/albums/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ album_ids: albumIds }),
      signal,
    }),

  monthlyRanking: (
    params: {
      month?: string;
      status?: "mtd" | "finalized";
      include_partial?: boolean;
      page?: number;
      limit?: number;
    },
    signal?: AbortSignal,
  ) => request<MonthlyRankingResponse>(`/api/v1/rankings/monthly${query(params)}`, { signal }),

  listGroups: (params: ListGroupsParams, signal?: AbortSignal) =>
    request<PaginatedGroups>(`/api/v1/groups${query({ ...params })}`, { signal }),

  getGroup: (id: string, signal?: AbortSignal) =>
    request<GroupDetail>(`/api/v1/groups/${encodeURIComponent(id)}`, { signal }),

  groupYouTube: (id: string, signal?: AbortSignal) =>
    request<GroupYouTubeResponse>(`/api/v1/groups/${encodeURIComponent(id)}/youtube`, { signal }),

  activeModels: (signal?: AbortSignal) =>
    request<ModelsStatusResponse>("/api/v1/models/active", { signal }),

  predictSales: (albumId: string, horizons: Horizon[], signal?: AbortSignal) =>
    request<SalesPredictionResponse>("/api/v1/predictions/sales", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ album_id: albumId, horizons }),
      signal,
    }),
};
