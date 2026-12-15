"""Album catalog ingestion (mocked MusicBrainz HTTP) and album/group API filters on the test DB."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Album, Artist, Song
from app.ingestion.album_catalog import AlbumCatalogIngestion, cover_url
from app.integrations.musicbrainz import MusicBrainzClient
from app.schemas.external.musicbrainz import MBRelease
from tests.conftest import make_settings
from tests.helpers import Recorder, mbid, no_sleep
from tests.integration.test_catalog import _client, _store
from tests.unit.test_catalog_integrations import group_payload

pytestmark = pytest.mark.db
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
GROUP = mbid(1)
OTHER = mbid(99)


def release(
    n: int,
    rg: int,
    *,
    primary: str = GROUP,
    front: bool = True,
    secondary: list[str] | None = None,
    date: str = "2024-01-02",
    title: str = "Test EP",
) -> dict[str, Any]:
    credit = [{"artist": {"id": primary, "name": "X"}}]
    return {
        "id": mbid(1000 + n),
        "title": title,
        "status": "Official",
        "date": date,
        "barcode": "880000000000" + str(n),
        "artist-credit": credit,
        "cover-art-archive": {"front": front, "artwork": front},
        "release-group": {
            "id": mbid(500 + rg),
            "title": title,
            "primary-type": "EP",
            "secondary-types": secondary or [],
            "first-release-date": date,
            "artist-credit": credit,
        },
        "media": [
            {
                "position": 1,
                "track-count": 2,
                "tracks": [
                    {"title": "One", "position": 1, "recording": {"id": mbid(2000 + n)}},
                    {"title": "Two", "position": 2, "recording": {"id": mbid(3000 + n)}},
                ],
            }
        ],
    }


RELEASES = [
    release(1, 1, date="2024-01-02", title="Own EP"),  # representative (earliest), has art
    release(2, 1, date="2024-03-01", title="Own EP"),  # other edition of the same album
    release(3, 2, front=False, title="No Art EP"),
    release(4, 3, primary=OTHER, title="Member Solo feat. Group"),  # group only featured
    release(5, 4, secondary=["Compilation"], title="Best Of"),
]


def _ingest(factory: sessionmaker[Session], releases: list[dict[str, Any]]) -> Any:
    def route(request: httpx.Request) -> httpx.Response:
        assert request.url.params["artist"] == GROUP
        assert "release-groups" in request.url.params["inc"]
        return httpx.Response(200, json={"release-count": len(releases), "releases": releases})

    client = MusicBrainzClient(
        make_settings(), http_client=Recorder(route).client(), sleep=no_sleep
    )
    return AlbumCatalogIngestion(client, factory, ["album", "ep"], now=lambda: NOW).run()


def test_album_catalog_classifies_and_is_idempotent(
    factory: sessionmaker[Session], session: Session
) -> None:
    group = _store(factory, group_payload())
    first = _ingest(factory, RELEASES)
    assert (first.groups, first.albums, first.albums_with_cover) == (1, 2, 1)
    assert first.skipped_other_primary_artist == 1 and first.skipped_secondary_types == 1
    _ingest(factory, RELEASES)  # second run: same rows, no duplicates
    albums = session.execute(select(Album).order_by(Album.title)).scalars().all()
    assert [a.title for a in albums] == ["No Art EP", "Own EP"]
    assert all(a.artist_id == group.id and a.catalog_synced_at for a in albums)
    own = albums[1]
    assert own.musicbrainz_release_id == mbid(1001)
    assert own.cover_image_url == f"https://coverartarchive.org/release/{mbid(1001)}/front-500"
    assert albums[0].cover_image_url is None  # no artwork: never borrowed from another album
    assert session.execute(select(func.count()).select_from(Song)).scalar_one() == 4
    # the featured artist is not created by this pipeline
    assert (
        session.execute(
            select(func.count()).select_from(Artist).where(Artist.musicbrainz_id == OTHER)
        ).scalar_one()
        == 0
    )


def test_same_title_release_groups_stay_separate_with_disambiguation(
    factory: sessionmaker[Session], session: Session
) -> None:
    _store(factory, group_payload())
    jp = release(6, 5, date="2024-05-01", title="Own EP")
    jp["release-group"]["disambiguation"] = "Japanese version"
    _ingest(factory, [*RELEASES, jp])
    _ingest(factory, [*RELEASES, jp])  # re-run: still exactly two "Own EP" rows
    rows = session.execute(
        select(Album.title, Album.title_disambiguation, Album.musicbrainz_release_group_id)
        .where(Album.title == "Own EP")
        .order_by(Album.release_date)
    ).all()
    # official title untouched; the disambiguation is stored apart, never merged into the title
    assert [(r.title, r.title_disambiguation) for r in rows] == [
        ("Own EP", None),
        ("Own EP", "Japanese version"),
    ]
    assert len({r.musicbrainz_release_group_id for r in rows}) == 2


def test_cover_falls_back_to_release_group_front_only_when_caa_has_one() -> None:
    rep = MBRelease.model_validate(release(1, 1, front=False))
    sibling = MBRelease.model_validate(release(2, 1, front=True))
    assert cover_url(rep, [rep, sibling]) == (
        f"https://coverartarchive.org/release-group/{mbid(501)}/front-500"
    )
    assert cover_url(rep, [rep]) is None


def test_spotify_cover_is_not_overwritten(factory: sessionmaker[Session], session: Session) -> None:
    _store(factory, group_payload())
    _ingest(factory, RELEASES[:1])
    album = session.execute(select(Album)).scalar_one()
    album.cover_image_url = "https://i.scdn.co/image/test"
    session.commit()
    _ingest(factory, RELEASES[:1])
    session.refresh(album)
    assert album.cover_image_url == "https://i.scdn.co/image/test"


@pytest.fixture
def two_groups(factory: sessionmaker[Session]) -> dict[str, Any]:
    a = _store(factory, group_payload())
    b = _store(
        factory,
        group_payload(
            id=mbid(2),
            name="Other Boys",
            aliases=[],
            relations=[],
            disambiguation="South Korean boy group",
        ),
    )
    with factory() as s, s.begin():
        s.add_all(
            [
                Album(
                    artist_id=a.id,
                    title="Alpha Album",
                    release_type="album",
                    release_date=datetime(2020, 5, 1).date(),
                    musicbrainz_release_group_id=mbid(701),
                    cover_image_url="https://coverartarchive.org/release/x/front-500",
                ),
                Album(
                    artist_id=b.id,
                    title="Beta EP",
                    release_type="ep",
                    release_date=datetime(2023, 2, 1).date(),
                    spotify_album_id="TestSpotifyId000000001",
                ),
            ]
        )
    return {"a": a, "b": b}


def test_albums_api_spans_groups_and_filters(
    factory: sessionmaker[Session], two_groups: dict[str, Any]
) -> None:
    client: TestClient = _client(factory, make_settings())
    body = client.get("/api/v1/albums").json()
    assert {i["artist"]["name"] for i in body["items"]} == {"Test Group", "Other Boys"}
    assert client.get("/api/v1/albums?release_type=ep").json()["items"][0]["title"] == "Beta EP"
    assert client.get("/api/v1/albums?release_year=2020").json()["total_items"] == 1
    by_artist = client.get("/api/v1/albums?artist=other").json()["items"]
    assert [i["title"] for i in by_artist] == ["Beta EP"]
    alpha = client.get("/api/v1/albums?search=alpha").json()["items"][0]
    assert alpha["cover_image_source"] == "cover_art_archive"
    assert alpha["artist"]["artist_type"] == "group"
    assert alpha["musicbrainz_url"].endswith(mbid(701))
    beta = by_artist[0]
    assert beta["spotify_url"] == "https://open.spotify.com/album/TestSpotifyId000000001"
    assert beta["cover_image_source"] is None
    ids = [alpha["id"], beta["id"]]
    compared = client.post("/api/v1/albums/compare", json={"album_ids": ids}).json()
    assert {a["artist"]["name"] for a in compared["albums"]} == {"Test Group", "Other Boys"}
    assert client.get("/api/v1/albums?release_type=lp").status_code == 422


def test_groups_has_albums_and_spotify_filters(
    factory: sessionmaker[Session], two_groups: dict[str, Any]
) -> None:
    client = _client(factory, make_settings())
    with_albums = client.get("/api/v1/groups?has_albums=true").json()
    assert with_albums["total_items"] == 2
    covers = {g["name"]: g["latest_album_cover_url"] for g in with_albums["items"]}
    # own album artwork only; a group whose album has no cover gets null, not another's cover
    assert covers == {
        "Test Group": "https://coverartarchive.org/release/x/front-500",
        "Other Boys": None,
    }
    unlinked = client.get("/api/v1/groups?spotify_linked=false").json()["items"]
    assert [g["name"] for g in unlinked] == ["Other Boys"]
