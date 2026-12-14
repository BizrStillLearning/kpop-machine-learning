"""Live, read-through YouTube data for a group's linked channel. Nothing is written to the DB.

Gated twice: YOUTUBE_COMPLIANCE_APPROVED (owner decision, PENDING) and YOUTUBE_API_KEY. Responses
are cached in process memory for YOUTUBE_CACHE_TTL_SECONDS (default 1 h, max 24 h) so repeated
page views do not spend quota. 3 quota units per uncached group (channels + playlistItems +
videos). No search.list, no stored statistics, no derived scores or rankings.
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.config import Settings
from app.core.errors import AppError, QuotaExceededError
from app.db.models import Artist
from app.integrations.youtube import INTEGRATION_STATUS, QuotaBudget, YouTubeClient
from app.schemas.api import GroupYouTubeResponse, YouTubeVideoOut
from app.services.groups import channel_link

logger = logging.getLogger(__name__)

VIDEOS_PER_CHANNEL = 12

# shortcut: per-process cache and quota counter; use a shared store with multiple workers.
_cache: dict[str, tuple[float, GroupYouTubeResponse]] = {}
_lock = threading.Lock()
_budget: QuotaBudget | None = None


def quota_budget(settings: Settings) -> QuotaBudget:
    global _budget
    with _lock:
        if _budget is None or _budget.daily_units != settings.youtube_daily_quota_units:
            _budget = QuotaBudget(settings.youtube_daily_quota_units)
        return _budget


def quota_snapshot() -> dict[str, Any] | None:
    return _budget.snapshot() if _budget is not None else None


def clear_cache() -> None:
    with _lock:
        _cache.clear()


def group_youtube(
    artist: Artist, settings: Settings, *, client: YouTubeClient | None = None
) -> GroupYouTubeResponse:
    link = channel_link(artist)
    if not settings.youtube_compliance_approved:
        return GroupYouTubeResponse(status=INTEGRATION_STATUS, channel=link)
    if not settings.youtube_api_key.get_secret_value():
        return GroupYouTubeResponse(status="NOT_CONFIGURED", channel=link)
    if link is None:
        return GroupYouTubeResponse(status="NO_CHANNEL", channel=None)

    with _lock:
        hit = _cache.get(link.channel_id)
    if hit and hit[0] > time.monotonic():
        return hit[1]

    own_client = client is None
    yt = client or YouTubeClient(settings, budget=quota_budget(settings))
    try:
        result = _fetch(yt, link)
    except QuotaExceededError:
        return GroupYouTubeResponse(status="QUOTA_EXCEEDED", channel=link)
    except AppError as exc:
        logger.warning("youtube fetch failed", extra={"error": type(exc).__name__})
        return GroupYouTubeResponse(status="UNAVAILABLE", channel=link)
    finally:
        if own_client:
            yt.close()
    ttl = settings.youtube_cache_ttl_seconds
    result.cached_until = result.fetched_at + timedelta(seconds=ttl) if result.fetched_at else None
    with _lock:
        _cache[link.channel_id] = (time.monotonic() + ttl, result)
    return result


def _fetch(yt: YouTubeClient, link: Any) -> GroupYouTubeResponse:
    channel = yt.get_channel(link.channel_id)
    if channel is None:
        return GroupYouTubeResponse(status="CHANNEL_NOT_FOUND", channel=link)
    uploads = (
        channel.content_details.related_playlists.uploads
        if channel.content_details and channel.content_details.related_playlists
        else None
    )
    videos: list[YouTubeVideoOut] = []
    if uploads:
        for video in yt.get_videos(yt.list_upload_ids(uploads, VIDEOS_PER_CHANNEL)):
            snippet = video.snippet
            if snippet is None or snippet.channel_id != link.channel_id:
                continue  # only videos uploaded by the linked channel itself
            stats = video.statistics
            videos.append(
                YouTubeVideoOut(
                    video_id=video.id,
                    title=snippet.title,
                    published_at=snippet.published_at,
                    thumbnail_url=snippet.best_thumbnail,
                    url=f"https://www.youtube.com/watch?v={video.id}",
                    view_count=stats.view_count if stats else None,
                    like_count=stats.like_count if stats else None,
                    comment_count=stats.comment_count if stats else None,
                )
            )
    return GroupYouTubeResponse(
        status="OK",
        channel=link,
        channel_title=channel.snippet.title if channel.snippet else None,
        videos=videos,
        fetched_at=datetime.now(UTC),
    )
