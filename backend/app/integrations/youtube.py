"""YouTube Data API v3 adapter — ISOLATED and DISABLED (compliance PENDING).

Status: `DISABLED / PENDING`. Storage, refresh, deletion and derived-metric rules for YouTube API
Data (Developer Policies + Derived Metrics Policy) have not been approved by the project owner.
This module therefore:

- refuses to construct unless `compliance_approved=True` is passed explicitly (wired to
  `YOUTUBE_COMPLIANCE_APPROVED`, default false);
- only *fetches and validates* statistics — it never writes to the database. No pipeline in
  this codebase persists YouTube statistics yet.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import httpx
from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import ConfigurationError, ExternalAPIError, IntegrationDisabledError
from app.ingestion.normalize import is_valid_youtube_video_id
from app.integrations.http import RetryPolicy, send_with_retry
from app.schemas.external.youtube import YTStatistics, YTVideoListResponse

SOURCE = "youtube"
MAX_IDS_PER_CALL = 50  # videos.list accepts up to 50 IDs for 1 quota unit
INTEGRATION_STATUS = "DISABLED_PENDING_COMPLIANCE"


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

    def close(self) -> None:
        self._client.close()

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

    def _videos_list(self, ids: list[str]) -> YTVideoListResponse:
        params: dict[str, str | int] = {
            "part": "statistics",
            "id": ",".join(ids),
            "key": self._settings.youtube_api_key.get_secret_value(),
            "maxResults": MAX_IDS_PER_CALL,
        }
        response = send_with_retry(
            self._client,
            lambda: self._client.build_request("GET", f"{self._base}/videos", params=params),
            source=SOURCE,
            policy=self._policy,
            sleep=self._sleep,
        )
        try:
            return YTVideoListResponse.model_validate(response.json())
        except (ValueError, ValidationError) as exc:
            raise ExternalAPIError("youtube: invalid videos.list payload", source=SOURCE) from exc
