"""Validation schemas for Spotify Web API objects used by ingestion.

`popularity` and `followers` are OPTIONAL: Spotify's February 2026 Web API changelog lists them
as removed from album/artist responses. When absent they are stored as NULL — never as 0.
Spotify popularity is an algorithmic 0–100 indicator, NOT a stream count.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _SP(BaseModel):
    model_config = ConfigDict(extra="ignore")


class SpotifyImage(_SP):
    url: str
    width: int | None = None
    height: int | None = None


class SpotifyFollowers(_SP):
    total: int | None = Field(default=None, ge=0)


class SpotifySimpleArtist(_SP):
    id: str
    name: str


class SpotifyArtist(_SP):
    id: str
    name: str
    popularity: int | None = Field(default=None, ge=0, le=100)
    followers: SpotifyFollowers | None = None

    @property
    def followers_total(self) -> int | None:
        return self.followers.total if self.followers else None


class SpotifyAlbum(_SP):
    id: str
    name: str
    album_type: str | None = None
    release_date: str | None = None
    release_date_precision: str | None = None
    total_tracks: int | None = Field(default=None, ge=0)
    images: list[SpotifyImage] = Field(default_factory=list)
    artists: list[SpotifySimpleArtist] = Field(default_factory=list)
    popularity: int | None = Field(default=None, ge=0, le=100)

    @property
    def largest_image_url(self) -> str | None:
        if not self.images:
            return None
        return max(self.images, key=lambda i: (i.width or 0) * (i.height or 0)).url


class SpotifyToken(_SP):
    access_token: str
    token_type: str
    expires_in: int = Field(gt=0)
