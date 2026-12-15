"""Apple Music API payloads (charts). Field names follow Apple's documentation:
ChartResponse.results.albums[] -> {chart, name, data: [Albums], href?, next?};
Albums.attributes -> name, artistName, releaseDate (YYYY-MM-DD or YYYY), artwork, upc?, url.
A chart position is a popularity order, NOT a stream count.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _AM(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class AMArtwork(_AM):
    url: str  # template with {w}x{h}
    width: int | None = None
    height: int | None = None


class AMAlbumAttributes(_AM):
    name: str
    artist_name: str = Field(alias="artistName")
    release_date: str | None = Field(default=None, alias="releaseDate")
    artwork: AMArtwork | None = None
    upc: str | None = None
    url: str | None = None
    is_single: bool | None = Field(default=None, alias="isSingle")
    is_compilation: bool | None = Field(default=None, alias="isCompilation")
    track_count: int | None = Field(default=None, alias="trackCount")
    record_label: str | None = Field(default=None, alias="recordLabel")


class AMAlbum(_AM):
    id: str
    type: str
    attributes: AMAlbumAttributes | None = None


class AMAlbumsChart(_AM):
    chart: str
    name: str
    data: list[AMAlbum] = Field(default_factory=list)
    href: str | None = None
    next: str | None = None


class AMChartResults(_AM):
    albums: list[AMAlbumsChart] = Field(default_factory=list)


class AMChartResponse(_AM):
    results: AMChartResults
