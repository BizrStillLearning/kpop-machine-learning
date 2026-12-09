"""Validation schemas for YouTube Data API v3 `videos.list` (part=statistics).

Counts are cumulative lifetime values (strings in the API). Hidden/disabled counters are absent
and must stay NULL. Cumulative views must never be presented as monthly views.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _YT(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class YTStatistics(_YT):
    view_count: int | None = Field(default=None, alias="viewCount", ge=0)
    like_count: int | None = Field(default=None, alias="likeCount", ge=0)
    comment_count: int | None = Field(default=None, alias="commentCount", ge=0)


class YTVideo(_YT):
    id: str
    statistics: YTStatistics | None = None


class YTVideoListResponse(_YT):
    items: list[YTVideo] = Field(default_factory=list)
