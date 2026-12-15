"""Validation schemas for the subset of MusicBrainz ws/2 JSON responses used by ingestion."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _MB(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class MBUrl(_MB):
    resource: str


class MBLifeSpan(_MB):
    begin: str | None = None
    end: str | None = None
    ended: bool | None = None


class MBArtistRef(_MB):
    id: str
    name: str
    type: str | None = None
    sort_name: str | None = Field(default=None, alias="sort-name")
    disambiguation: str | None = None


class MBLabelRef(_MB):
    id: str
    name: str


class MBRelation(_MB):
    type: str | None = None
    target_type: str | None = Field(default=None, alias="target-type")
    direction: str | None = None
    begin: str | None = None
    end: str | None = None
    ended: bool | None = None
    attributes: list[str] = Field(default_factory=list)
    url: MBUrl | None = None
    artist: MBArtistRef | None = None
    label: MBLabelRef | None = None


class MBAlias(_MB):
    name: str
    locale: str | None = None
    type: str | None = None


class MBArtistCredit(_MB):
    name: str | None = None
    artist: MBArtistRef


class MBTag(_MB):
    name: str
    count: int = 0


class MBArtist(_MB):
    id: str
    name: str
    type: str | None = None
    country: str | None = None
    disambiguation: str | None = None
    tags: list[MBTag] = Field(default_factory=list)
    life_span: MBLifeSpan | None = Field(default=None, alias="life-span")
    aliases: list[MBAlias] = Field(default_factory=list)
    relations: list[MBRelation] = Field(default_factory=list)


class MBArtistSearch(_MB):
    count: int = Field(ge=0)
    offset: int = Field(default=0, ge=0)
    artists: list[MBArtist] = Field(default_factory=list)


class MBReleaseGroup(_MB):
    id: str
    title: str
    disambiguation: str | None = None
    primary_type: str | None = Field(default=None, alias="primary-type")
    secondary_types: list[str] = Field(default_factory=list, alias="secondary-types")
    first_release_date: str | None = Field(default=None, alias="first-release-date")
    artist_credit: list[MBArtistCredit] = Field(default_factory=list, alias="artist-credit")


class MBReleaseGroupBrowse(_MB):
    release_group_count: int = Field(alias="release-group-count", ge=0)
    release_group_offset: int = Field(default=0, alias="release-group-offset", ge=0)
    release_groups: list[MBReleaseGroup] = Field(default_factory=list, alias="release-groups")


class MBRecording(_MB):
    id: str
    title: str | None = None
    length: int | None = None


class MBTrack(_MB):
    id: str | None = None
    title: str
    position: int | None = None
    length: int | None = Field(default=None, ge=0)
    recording: MBRecording | None = None


class MBMedium(_MB):
    position: int | None = None
    track_count: int = Field(default=0, alias="track-count", ge=0)
    tracks: list[MBTrack] = Field(default_factory=list)


class MBCoverArtArchive(_MB):
    front: bool = False
    artwork: bool = False


class MBRelease(_MB):
    id: str
    title: str
    status: str | None = None
    date: str | None = None
    country: str | None = None
    barcode: str | None = None
    media: list[MBMedium] = Field(default_factory=list)
    relations: list[MBRelation] = Field(default_factory=list)
    # Present on browse requests with inc=release-groups / artist-credits.
    release_group: MBReleaseGroup | None = Field(default=None, alias="release-group")
    artist_credit: list[MBArtistCredit] = Field(default_factory=list, alias="artist-credit")
    cover_art_archive: MBCoverArtArchive | None = Field(default=None, alias="cover-art-archive")

    @property
    def track_count(self) -> int:
        return sum(m.track_count for m in self.media)


class MBReleaseBrowse(_MB):
    release_count: int = Field(alias="release-count", ge=0)
    release_offset: int = Field(default=0, alias="release-offset", ge=0)
    releases: list[MBRelease] = Field(default_factory=list)
