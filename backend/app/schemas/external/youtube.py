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


class YTThumbnail(_YT):
    url: str
    width: int | None = None
    height: int | None = None


class YTSnippet(_YT):
    title: str | None = None
    published_at: str | None = Field(default=None, alias="publishedAt")
    channel_id: str | None = Field(default=None, alias="channelId")
    custom_url: str | None = Field(default=None, alias="customUrl")
    thumbnails: dict[str, YTThumbnail] = Field(default_factory=dict)

    @property
    def best_thumbnail(self) -> str | None:
        for key in ("high", "medium", "default"):
            if key in self.thumbnails:
                return self.thumbnails[key].url
        return None


class YTVideo(_YT):
    id: str
    snippet: YTSnippet | None = None
    statistics: YTStatistics | None = None


class YTRelatedPlaylists(_YT):
    uploads: str | None = None


class YTChannelContent(_YT):
    related_playlists: YTRelatedPlaylists | None = Field(default=None, alias="relatedPlaylists")


class YTChannel(_YT):
    id: str
    snippet: YTSnippet | None = None
    content_details: YTChannelContent | None = Field(default=None, alias="contentDetails")


class YTChannelListResponse(_YT):
    items: list[YTChannel] = Field(default_factory=list)


class YTPlaylistItemContent(_YT):
    video_id: str = Field(alias="videoId")


class YTPlaylistItem(_YT):
    content_details: YTPlaylistItemContent = Field(alias="contentDetails")


class YTPlaylistItemListResponse(_YT):
    items: list[YTPlaylistItem] = Field(default_factory=list)


class YTVideoListResponse(_YT):
    items: list[YTVideo] = Field(default_factory=list)
