"""K-pop group directory queries (artists imported by the MusicBrainz catalog sync)."""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import String, and_, case, cast, func, or_, select
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.models import Album, Artist, ArtistLabelRelation, ArtistMembership
from app.schemas.api import (
    FieldProvenance,
    GroupDetail,
    GroupMember,
    GroupSources,
    GroupSummary,
    LabelRelationOut,
    PaginatedGroups,
    SpotifyArtistLink,
    YouTubeChannelLink,
)
from app.services.catalog import _escape_like

# Industry convention (not an official classification); boundaries documented in the API.
GENERATION_YEARS: dict[str, tuple[int, int | None]] = {
    "gen3": (2012, 2017),
    "gen4": (2018, 2022),
    "gen5": (2023, None),
}


def generation_for(debut_year: int | None) -> str | None:
    if debut_year is None:
        return None
    for name, (start, end) in GENERATION_YEARS.items():
        if debut_year >= start and (end is None or debut_year <= end):
            return name
    return None


def _generation_filter(generation: str):  # type: ignore[no-untyped-def]
    start, end = GENERATION_YEARS[generation]
    cond = Artist.debut_year >= start
    return and_(cond, Artist.debut_year <= end) if end is not None else cond


def group_base_filter():  # type: ignore[no-untyped-def]
    return and_(Artist.catalog_synced_at.is_not(None), Artist.artist_type == "group")


@dataclass(frozen=True)
class GroupListParams:
    search: str | None = None
    generation: str | None = None
    group_category: str | None = None
    status: str | None = None
    spotify_linked: bool | None = None
    has_albums: bool | None = None
    sort_by: str = "name"
    order: str = "asc"
    page: int = 1
    limit: int = 24


RECORDING_CONTRACT = "recording contract"


def group_status(ended: bool | None) -> str:
    """MusicBrainz records disbandment (life-span end) but not hiatus or activity."""
    if ended is None:
        return "unknown"
    return "disbanded" if ended else "no_end_recorded"


def _provenance(artist: Artist, has_labels: bool) -> dict[str, FieldProvenance]:
    def reported(present: bool, source: str | None) -> FieldProvenance:
        if not present:
            return FieldProvenance(verification="MISSING", source=None)
        return FieldProvenance(verification="SOURCE_REPORTED", source=source)

    return {
        "status": reported(artist.ended is not None, "musicbrainz_life_span"),
        "debut_year": reported(artist.debut_year is not None, "musicbrainz_life_span"),
        "group_category": reported(artist.group_category is not None, artist.group_category_source),
        "labels": reported(has_labels, "musicbrainz_label_relations"),
        "generation": (
            FieldProvenance(verification="INFERRED", source="debut_year")
            if generation_for(artist.debut_year)
            else FieldProvenance(verification="MISSING", source=None)
        ),
    }


def _current_labels() -> Any:
    """Names of current recording-contract labels, newest contract first."""
    rel = ArtistLabelRelation
    return (
        select(
            func.coalesce(
                func.array_agg(func.distinct(rel.label_name)),
                cast([], ARRAY(String)),
            )
        )
        .where(
            rel.artist_id == Artist.id,
            rel.relation_type == RECORDING_CONTRACT,
            rel.ended.is_(False),
        )
        .correlate(Artist)
        .scalar_subquery()
    )


def _current_members_subquery():  # type: ignore[no-untyped-def]
    return (
        select(
            ArtistMembership.group_id,
            func.count(func.distinct(ArtistMembership.member_id)).label("n"),
        )
        .where(ArtistMembership.ended.is_(False))
        .group_by(ArtistMembership.group_id)
        .subquery("current_members")
    )


def _summary(
    artist: Artist,
    members: int | None,
    cover: str | None = None,
    labels: list[str] | None = None,
) -> GroupSummary:
    current_labels = list(labels or [])
    return GroupSummary(
        id=artist.id,
        name=artist.name,
        aliases=list(artist.aliases or []),
        generation=generation_for(artist.debut_year),
        group_category=artist.group_category,
        debut_year=artist.debut_year,
        country=artist.country,
        current_labels=current_labels,
        status=group_status(artist.ended),
        provenance=_provenance(artist, bool(current_labels)),
        image_url=artist.image_url,
        current_member_count=members or 0,
        spotify_artist_id=artist.spotify_artist_id,
        youtube_channel_id=artist.youtube_channel_id,
        latest_album_cover_url=cover,
    )


def _latest_cover() -> Any:
    """Artwork of the group's own most recent album that has one (never another group's)."""
    return (
        select(Album.cover_image_url)
        .where(Album.artist_id == Artist.id, Album.cover_image_url.is_not(None))
        .order_by(Album.release_date.desc().nulls_last(), Album.id)
        .limit(1)
        .correlate(Artist)
        .scalar_subquery()
    )


def list_groups(session: Session, params: GroupListParams) -> PaginatedGroups:
    counts = _current_members_subquery()
    filters = [group_base_filter()]
    if params.search:
        pattern = f"%{_escape_like(params.search.strip())}%"
        filters.append(
            or_(
                Artist.name.ilike(pattern, escape="\\"),
                cast(Artist.aliases, String).ilike(pattern, escape="\\"),
            )
        )
    if params.generation:
        filters.append(_generation_filter(params.generation))
    if params.group_category:
        filters.append(Artist.group_category == params.group_category)
    if params.spotify_linked is not None:
        sp = Artist.spotify_artist_id
        filters.append(sp.is_not(None) if params.spotify_linked else sp.is_(None))
    if params.has_albums is not None:
        exists = select(Album.id).where(Album.artist_id == Artist.id).exists()
        filters.append(exists if params.has_albums else ~exists)
    if params.status == "no_end_recorded":
        filters.append(Artist.ended.is_(False))
    elif params.status == "disbanded":
        filters.append(Artist.ended.is_(True))
    elif params.status == "unknown":
        filters.append(Artist.ended.is_(None))

    base = select(Artist, counts.c.n, _latest_cover(), _current_labels()).outerjoin(
        counts, counts.c.group_id == Artist.id
    )
    base = base.where(*filters)
    total = session.execute(
        select(func.count()).select_from(base.with_only_columns(Artist.id).subquery())
    ).scalar_one()
    col = func.lower(Artist.name) if params.sort_by == "name" else Artist.debut_year
    primary = col.asc().nulls_last() if params.order == "asc" else col.desc().nulls_last()
    rows = session.execute(
        base.order_by(primary, Artist.name.asc(), Artist.id.asc())
        .offset((params.page - 1) * params.limit)
        .limit(params.limit)
    ).all()
    return PaginatedGroups(
        page=params.page,
        limit=params.limit,
        total_items=total,
        total_pages=math.ceil(total / params.limit) if total else 0,
        items=[_summary(a, n, cover, labels) for a, n, cover, labels in rows],
    )


def get_group(session: Session, group_id: uuid.UUID) -> Artist:
    artist = session.execute(
        select(Artist).where(Artist.id == group_id, group_base_filter())
    ).scalar_one_or_none()
    if artist is None:
        raise NotFoundError(f"group {group_id} not found")
    return artist


def group_detail(session: Session, group_id: uuid.UUID) -> GroupDetail:
    artist = get_group(session, group_id)
    rows = session.execute(
        select(ArtistMembership, Artist)
        .join(Artist, Artist.id == ArtistMembership.member_id)
        .where(ArtistMembership.group_id == artist.id)
        .order_by(
            ArtistMembership.ended.asc(),
            case((ArtistMembership.begin.is_(None), 1), else_=0),
            ArtistMembership.begin.asc(),
            Artist.name.asc(),
        )
    ).all()
    # MusicBrainz stores one relation per attribute (e.g. "lead vocals", "task") for the same
    # person and period: merge those into one member so a person is listed once per tenure.
    by_tenure: dict[tuple[uuid.UUID, str | None, str | None, bool], GroupMember] = {}
    for m, person in rows:
        key = (person.id, m.begin, m.end, m.ended)
        attributes = list(m.attributes or [])
        if key in by_tenure:
            merged = by_tenure[key].attributes
            merged.extend(a for a in attributes if a not in merged)
            continue
        by_tenure[key] = GroupMember(
            artist_id=person.id,
            name=person.name,
            musicbrainz_id=person.musicbrainz_id,
            begin=m.begin,
            end=m.end,
            membership_status="former" if m.ended else "current",
            attributes=attributes,
        )
    members = list(by_tenure.values())
    current = len({m.artist_id for m in members if m.membership_status == "current"})
    album_count = session.execute(
        select(func.count()).select_from(Album).where(Album.artist_id == artist.id)
    ).scalar_one()
    relations = session.execute(
        select(ArtistLabelRelation)
        .where(ArtistLabelRelation.artist_id == artist.id)
        .order_by(
            ArtistLabelRelation.ended.asc(),
            ArtistLabelRelation.begin.desc().nulls_last(),
            ArtistLabelRelation.label_name.asc(),
        )
    ).scalars()
    label_relations = [
        LabelRelationOut(
            name=r.label_name,
            musicbrainz_label_id=r.label_mbid,
            musicbrainz_url=f"https://musicbrainz.org/label/{r.label_mbid}",
            relation_type=r.relation_type,
            begin=r.begin,
            end=r.end,
            relation_status="former" if r.ended else "current",
        )
        for r in relations
    ]
    current_labels = list(
        dict.fromkeys(
            r.name
            for r in label_relations
            if r.relation_status == "current" and r.relation_type == RECORDING_CONTRACT
        )
    )
    summary = _summary(artist, current, labels=current_labels)
    return GroupDetail(
        **summary.model_dump(),
        disambiguation=artist.disambiguation,
        debut_date=artist.debut_date,
        members=members,
        label_relations=label_relations,
        album_count=album_count,
        spotify=(
            SpotifyArtistLink(
                artist_id=artist.spotify_artist_id,
                url=f"https://open.spotify.com/artist/{artist.spotify_artist_id}",
                image_url=artist.image_url,
                synced_at=artist.spotify_synced_at,
            )
            if artist.spotify_artist_id
            else None
        ),
        youtube=channel_link(artist),
        sources=GroupSources(
            musicbrainz_url=(
                f"https://musicbrainz.org/artist/{artist.musicbrainz_id}"
                if artist.musicbrainz_id
                else None
            ),
            official_url=artist.official_url,
            catalog_synced_at=artist.catalog_synced_at,
        ),
        updated_at=artist.updated_at,
    )


def channel_link(artist: Artist) -> YouTubeChannelLink | None:
    if not artist.youtube_channel_id:
        return None
    return YouTubeChannelLink(
        channel_id=artist.youtube_channel_id,
        url=f"https://www.youtube.com/channel/{artist.youtube_channel_id}",
    )
