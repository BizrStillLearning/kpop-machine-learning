from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_session, settings_dep
from app.core.config import Settings
from app.schemas.api import AlbumDetail, CompareRequest, CompareResponse, PaginatedAlbums
from app.services.catalog import AlbumListParams, album_details, list_albums

router = APIRouter(prefix="/albums", tags=["albums"])

MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"


@router.get("", response_model=PaginatedAlbums)
def get_albums(
    session: Session = Depends(get_session),
    search: Annotated[str | None, Query(max_length=200)] = None,
    artist_id: uuid.UUID | None = None,
    release_year: Annotated[int | None, Query(ge=1900, le=2100)] = None,
    release_month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None,
    release_type: Literal["album", "ep", "single", "other"] | None = None,
    artist: Annotated[str | None, Query(max_length=200)] = None,
    sort_by: Literal["release_date", "spotify_popularity"] = "release_date",
    order: Literal["asc", "desc"] = "desc",
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginatedAlbums:
    return list_albums(
        session,
        AlbumListParams(
            search=search or None,
            artist_id=artist_id,
            release_year=release_year,
            release_month=release_month,
            release_type=release_type,
            artist=artist or None,
            sort_by=sort_by,
            order=order,
            page=page,
            limit=limit,
        ),
    )


@router.get("/{album_id}", response_model=AlbumDetail)
def get_album(
    album_id: uuid.UUID,
    session: Session = Depends(get_session),
    settings: Settings = Depends(settings_dep),
) -> AlbumDetail:
    (detail,) = album_details(session, settings, [album_id], include_children=True)
    assert isinstance(detail, AlbumDetail)
    return detail


@router.post("/compare", response_model=CompareResponse)
def compare_albums(
    body: CompareRequest,
    session: Session = Depends(get_session),
    settings: Settings = Depends(settings_dep),
) -> CompareResponse:
    albums = album_details(session, settings, body.album_ids, include_children=False)
    return CompareResponse(albums=albums, generated_at=datetime.now(UTC))
