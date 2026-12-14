"""YouTube Data API v3 adapter — ISOLATED and DISABLED by default (compliance PENDING).

Status: `DISABLED / PENDING`. Storage, refresh, deletion and derived-metric rules for YouTube API
Data (Developer Policies + Derived Metrics Policy) have not been approved by the project owner.
This module therefore:

- refuses to construct unless `compliance_approved=True` is passed explicitly (wired to
  `YOUTUBE_COMPLIANCE_APPROVED`, default false);
- only *fetches and validates* data — it never writes to the database. No pipeline in this
  codebase persists YouTube statistics;
- uses only cheap read endpoints (`channels.list`, `playlistItems.list`, `videos.list`: 1 unit
  each). `search.list` (100 units) is never called;
- enforces a local daily unit budget (`YOUTUBE_DAILY_QUOTA_UNITS`) and stops calling the API
  after a `quotaExceeded`/`dailyLimitExceeded` response until the next Pacific-time midnight,
  which is when Google resets the daily quota.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.core.errors import (
    ConfigurationError,
    ExternalAPIError,
    IntegrationDisabledError,
    QuotaExceededError,
)
from app.ingestion.normalize import is_valid_youtube_video_id
from app.integrations.http import RetryPolicy, send_with_retry
from app.schemas.external.youtube import (
    YTChannel,
    YTChannelListResponse,
    YTPlaylistItemListResponse,
    YTStatistics,
    YTVideo,
    YTVideoListResponse,
)

SOURCE = "youtube"
MAX_IDS_PER_CALL = 50  # videos.list accepts up to 50 IDs for 1 quota unit
INTEGRATION_STATUS = "DISABLED_PENDING_COMPLIANCE"
QUOTA_REASONS = frozenset({"quotaExceeded", "dailyLimitExceeded"})

try:
    from zoneinfo import ZoneInfo

    _PACIFIC: Any = ZoneInfo("America/Los_Angeles")
except Exception:  # tzdata missing (e.g. minimal Windows images): fixed PST is close enough
    _PACIFIC = timezone(timedelta(hours=-8))


def next_quota_reset(now: datetime) -> datetime:
    local = now.astimezone(_PACIFIC)
    midnight = (local + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.astimezone(UTC)


class QuotaBudget:
    """Per-process unit counter. shortcut: not shared across workers/processes; move to the
    database or Redis before running more than one API worker."""

    def __init__(self, daily_units: int, *, now: Callable[[], datetime] | None = None) -> None:
        self.daily_units = daily_units
        self._now = now or (lambda: datetime.now(UTC))
        self._lock = threading.Lock()
        self._used = 0
        self._reset_at = next_quota_reset(self._now())
        self._exhausted = False

    def _roll(self) -> None:
        if self._now() >= self._reset_at:
            self._used, self._exhausted = 0, False
            self._reset_at = next_quota_reset(self._now())

    def spend(self, units: int) -> None:
        with self._lock:
            self._roll()
            if self._exhausted or self._used + units > self.daily_units:
                raise QuotaExceededError(
                    "YouTube daily quota budget exhausted",
                    details={"resets_at": self._reset_at.isoformat()},
                )
            self._used += units

    def mark_exhausted(self) -> None:
        with self._lock:
            self._exhausted = True

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            self._roll()
            return {
                "daily_budget_units": self.daily_units,
                "used_units": self._used,
                "exhausted": self._exhausted,
                "resets_at": self._reset_at.isoformat(),
            }


@dataclass(frozen=True)
class VideoStatisticsResult:
    video_id: str
    available: bool  # False => deleted/private/not returned: metrics must be NULL, never 0
    statistics: YTStatistics | None


class YouTubeClient:
    def __init__(
        self,
        settings: Settings,
        *,
        compliance_approved: bool | None = None,
        http_client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        budget: QuotaBudget | None = None,
    ) -> None:
        approved = (
            settings.youtube_compliance_approved
            if compliance_approved is None
            else compliance_approved
        )
        if not approved:
            raise IntegrationDisabledError(
                "YouTube integration is DISABLED: compliance review is PENDING "
                "(set YOUTUBE_COMPLIANCE_APPROVED only after owner approval)."
            )
        if not settings.youtube_api_key.get_secret_value():
            raise ConfigurationError("YOUTUBE_API_KEY is required")
        self._settings = settings
        self._base = settings.youtube_api_base_url.rstrip("/")
        self._client = http_client or httpx.Client(timeout=settings.http_timeout_seconds)
        self._policy = RetryPolicy(max_retries=settings.http_max_retries)
        self._sleep = sleep
        self._budget = budget or QuotaBudget(settings.youtube_daily_quota_units)

    def close(self) -> None:
        self._client.close()

    # -- low level ---------------------------------------------------------------------------
    def _call(self, resource: str, params: dict[str, str | int], model: type[Any]) -> Any:
        self._budget.spend(1)  # every endpoint used here costs 1 unit per request
        query = {**params, "key": self._settings.youtube_api_key.get_secret_value()}
        try:
            response = send_with_retry(
                self._client,
                lambda: self._client.build_request("GET", f"{self._base}/{resource}", params=query),
                source=SOURCE,
                policy=self._policy,
                sleep=self._sleep,
            )
        except ExternalAPIError as exc:
            if exc.http_status == 403 and _error_reasons(exc.details) & QUOTA_REASONS:
                self._budget.mark_exhausted()
                raise QuotaExceededError("YouTube API quota exceeded") from exc
            raise
        try:
            parsed: BaseModel = model.model_validate(response.json())
        except (ValueError, ValidationError) as exc:
            raise ExternalAPIError(f"youtube: invalid {resource} payload", source=SOURCE) from exc
        return parsed

    # -- public API --------------------------------------------------------------------------
    def get_channel(self, channel_id: str) -> YTChannel | None:
        page: YTChannelListResponse = self._call(
            "channels",
            {"part": "snippet,contentDetails", "id": channel_id, "maxResults": 1},
            YTChannelListResponse,
        )
        return next((c for c in page.items if c.id == channel_id), None)

    def list_upload_ids(self, uploads_playlist_id: str, max_results: int = 12) -> list[str]:
        page: YTPlaylistItemListResponse = self._call(
            "playlistItems",
            {
                "part": "contentDetails",
                "playlistId": uploads_playlist_id,
                "maxResults": min(max(max_results, 1), 50),
            },
            YTPlaylistItemListResponse,
        )
        return [item.content_details.video_id for item in page.items]

    def get_videos(self, video_ids: Sequence[str]) -> list[YTVideo]:
        ids = [v for v in dict.fromkeys(video_ids) if is_valid_youtube_video_id(v)]
        videos: list[YTVideo] = []
        for start in range(0, len(ids), MAX_IDS_PER_CALL):
            batch = ids[start : start + MAX_IDS_PER_CALL]
            videos += self._videos_list(batch, part="snippet,statistics").items
        return videos

    def fetch_video_statistics(self, video_ids: Sequence[str]) -> list[VideoStatisticsResult]:
        unique_ids = list(dict.fromkeys(video_ids))
        invalid = [v for v in unique_ids if not is_valid_youtube_video_id(v)]
        if invalid:
            raise ValueError(f"invalid YouTube video IDs: {invalid}")
        results: list[VideoStatisticsResult] = []
        for start in range(0, len(unique_ids), MAX_IDS_PER_CALL):
            batch = unique_ids[start : start + MAX_IDS_PER_CALL]
            found = {video.id: video for video in self._videos_list(batch).items}
            for vid in batch:
                video = found.get(vid)
                results.append(
                    VideoStatisticsResult(
                        video_id=vid,
                        available=video is not None,
                        statistics=video.statistics if video else None,
                    )
                )
        return results

    def _videos_list(self, ids: list[str], part: str = "statistics") -> YTVideoListResponse:
        result: YTVideoListResponse = self._call(
            "videos",
            {"part": part, "id": ",".join(ids), "maxResults": MAX_IDS_PER_CALL},
            YTVideoListResponse,
        )
        return result


def _error_reasons(details: Any) -> set[str]:
    """Google error body: {"code", "message", "errors": [{"reason": ...}]} (already unwrapped)."""
    if not isinstance(details, dict):
        return set()
    errors = details.get("errors") or []
    return {str(e["reason"]) for e in errors if isinstance(e, dict) and e.get("reason")}
