from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_session, settings_dep
from app.core.config import Settings
from app.schemas.api import GroupDetail, GroupYouTubeResponse, PaginatedGroups
from app.services.groups import GroupListParams, get_group, group_detail, list_groups
from app.services.youtube_live import group_youtube

router = APIRouter(prefix="/groups", tags=["groups"])


@router.get("", response_model=PaginatedGroups)
def get_groups(
    session: Session = Depends(get_session),
    search: Annotated[str | None, Query(max_length=200)] = None,
    generation: Literal["gen3", "gen4", "gen5"] | None = None,
    group_category: Literal["boy_group", "girl_group", "coed_group"] | None = None,
    status: Literal["no_end_recorded", "disbanded", "unknown"] | None = None,
    spotify_linked: bool | None = None,
    has_albums: bool | None = None,
    sort_by: Literal["name", "debut_year"] = "name",
    order: Literal["asc", "desc"] = "asc",
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 24,
) -> PaginatedGroups:
    return list_groups(
        session,
        GroupListParams(
            search=search or None,
            generation=generation,
            group_category=group_category,
            status=status,
            spotify_linked=spotify_linked,
            has_albums=has_albums,
            sort_by=sort_by,
            order=order,
            page=page,
            limit=limit,
        ),
    )


@router.get("/{group_id}", response_model=GroupDetail)
def get_group_detail(group_id: uuid.UUID, session: Session = Depends(get_session)) -> GroupDetail:
    return group_detail(session, group_id)


@router.get("/{group_id}/youtube", response_model=GroupYouTubeResponse)
def get_group_youtube(
    group_id: uuid.UUID,
    session: Session = Depends(get_session),
    settings: Settings = Depends(settings_dep),
) -> GroupYouTubeResponse:
    return group_youtube(get_group(session, group_id), settings)
