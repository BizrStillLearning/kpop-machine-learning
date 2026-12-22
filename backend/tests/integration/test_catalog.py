"""Catalog import, Spotify catalog sync and the groups/integrations API against the test DB."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_session, settings_dep
from app.core.config import Settings
from app.db.models import Album, Artist, ArtistLabelRelation, ArtistMembership, Song
from app.ingestion.catalog_pipeline import CatalogImport, normalize_group, store_group
from app.ingestion.spotify_catalog import SpotifyCatalogSync
from app.integrations.musicbrainz import MusicBrainzClient
from app.integrations.spotify import SpotifyClient
from app.main import create_app
from app.schemas.external.musicbrainz import MBArtist
from tests.conftest import make_settings
from tests.helpers import Recorder, make_album, mbid, no_sleep, spid
from tests.unit.test_catalog_integrations import CHANNEL, group_payload

pytestmark = pytest.mark.db
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def _store(factory: sessionmaker[Session], payload: dict[str, Any]) -> Artist:
    with factory() as s, s.begin():
        return store_group(s, normalize_group(MBArtist.model_validate(payload)), NOW)


def test_store_group_is_idempotent_and_replaces_memberships(
    factory: sessionmaker[Session], session: Session
) -> None:
    first = _store(factory, group_payload())
    second = _store(factory, group_payload())
    assert first.id == second.id
    assert session.execute(select(func.count()).select_from(Artist)).scalar_one() == 3
    assert session.execute(select(func.count()).select_from(ArtistMembership)).scalar_one() == 2
    # label relations are replaced, not duplicated, on re-sync
    assert session.execute(select(func.count()).select_from(ArtistLabelRelation)).scalar_one() == 3

    payload = group_payload()
    payload["relations"] = [
        r for r in payload["relations"] if r.get("artist", {}).get("id") != mbid(12)
    ]
    _store(factory, payload)
    assert session.execute(select(func.count()).select_from(ArtistMembership)).scalar_one() == 1
    # the former member's artist row is kept (no data deleted), only the relation changes
    assert session.execute(select(func.count()).select_from(Artist)).scalar_one() == 3


def test_catalog_import_end_to_end(factory: sessionmaker[Session], session: Session) -> None:
    def route(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/artist"):
            hit = {
                "id": mbid(1),
                "name": "Test Group",
                "type": "Group",
                "life-span": {"begin": "2019-01-20"},
            }
            old = {
                "id": mbid(2),
                "name": "Old Group",
                "type": "Group",
                "life-span": {"begin": "2009"},
            }
            person = {
                "id": mbid(3),
                "name": "Solo",
                "type": "Person",
                "life-span": {"begin": "2019"},
            }
            return httpx.Response(200, json={"count": 3, "artists": [hit, old, person]})
        return httpx.Response(200, json=group_payload())

    client = MusicBrainzClient(
        make_settings(), http_client=Recorder(route).client(), sleep=no_sleep
    )
    result = CatalogImport(client, factory, now=lambda: NOW).run("q")
    assert (result.discovered, result.processed, result.failed) == (1, 1, 0)
    group = session.execute(select(Artist).where(Artist.musicbrainz_id == mbid(1))).scalar_one()
    assert group.catalog_synced_at is not None and group.youtube_channel_id == CHANNEL


def _spotify_route(upc: str) -> Any:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "accounts.spotify.com":
            return httpx.Response(
                200, json={"access_token": "t", "token_type": "Bearer", "expires_in": 3600}
            )
        path = request.url.path
        if path.endswith(f"/artists/{spid(1)}"):
            img = [{"url": "https://i.scdn.co/image/test", "width": 640, "height": 640}]
            return httpx.Response(200, json={"id": spid(1), "name": "Test Group", "images": img})
        if path.endswith("/albums") and "/artists/" in path:
            items = [{"id": spid(50), "name": "Matched"}, {"id": spid(51), "name": "Unknown"}]
            return httpx.Response(200, json={"items": items, "next": None})
        album_id = path.rsplit("/", 1)[-1]
        tracks = [{"id": spid(60 + i), "track_number": i + 1} for i in range(2)]
        return httpx.Response(
            200,
            json={
                "id": album_id,
                "name": "x",
                "total_tracks": 2,
                "external_ids": {"upc": upc if album_id == spid(50) else "000000000001"},
                "tracks": {"items": tracks},
            },
        )

    return handler


def test_spotify_catalog_sync_links_by_upc_only(
    factory: sessionmaker[Session], session: Session
) -> None:
    group = _store(factory, group_payload())
    with factory() as s, s.begin():
        album = make_album(s, s.get(Artist, group.id), "Same Title", barcode="0880477512345")
        s.add_all([Song(album_id=album.id, title=f"T{i}", track_number=i) for i in (1, 2)])
        make_album(s, s.get(Artist, group.id), "Unknown")  # same title as a Spotify album
        album_id = album.id

    client = SpotifyClient(
        make_settings(),
        http_client=Recorder(_spotify_route("880477512345")).client(),
        sleep=no_sleep,
    )
    result = SpotifyCatalogSync(client, factory, now=lambda: NOW).run()
    assert (result.processed, result.albums_linked, result.tracks_linked) == (1, 1, 2)
    assert result.unmatched_spotify_albums == 1  # title match alone never links
    linked = session.get(Album, album_id)
    assert linked is not None and linked.spotify_album_id == spid(50)
    assert session.execute(select(func.count()).select_from(Album)).scalar_one() == 2
    artist = session.get(Artist, group.id)
    assert artist is not None and artist.image_url and artist.spotify_synced_at


# -- API -------------------------------------------------------------------------------------
def _client(factory: sessionmaker[Session], settings: Settings) -> TestClient:
    app = create_app(settings)

    def session_dep() -> Iterator[Session]:
        with factory() as s:
            yield s

    app.dependency_overrides[get_session] = session_dep
    app.dependency_overrides[settings_dep] = lambda: settings
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def groups(factory: sessionmaker[Session]) -> dict[str, Artist]:
    girl = _store(factory, group_payload())
    boy = _store(
        factory,
        group_payload(
            id=mbid(2),
            name="Other Boys",
            disambiguation="South Korean boy group",
            aliases=[],
            relations=[],
            **{"life-span": {"begin": "2013-06-13", "ended": True}},
        ),
    )
    return {"girl": girl, "boy": boy}


def test_groups_list_filters(factory: sessionmaker[Session], groups: dict[str, Artist]) -> None:
    client = _client(factory, make_settings())
    body = client.get("/api/v1/groups").json()
    assert body["total_items"] == 2  # members are artists too, but not groups
    assert "industry convention" in body["generation_note"]
    assert [g["name"] for g in client.get("/api/v1/groups?generation=gen3").json()["items"]] == [
        "Other Boys"
    ]
    girls = client.get("/api/v1/groups?group_category=girl_group").json()["items"]
    assert [g["name"] for g in girls] == ["Test Group"]
    assert girls[0]["current_member_count"] == 1
    assert client.get("/api/v1/groups?search=테스트").json()["total_items"] == 1  # alias
    assert client.get("/api/v1/groups?status=disbanded").json()["items"][0]["status"] == "disbanded"
    # no end recorded is not presented as "active" (MusicBrainz does not model hiatus)
    no_end = client.get("/api/v1/groups?status=no_end_recorded").json()["items"]
    assert [g["status"] for g in no_end] == ["no_end_recorded"]
    assert client.get("/api/v1/groups?status=active").status_code == 422
    assert client.get("/api/v1/groups?status=unknown").json()["total_items"] == 0
    assert "agency_name" not in girls[0]
    assert girls[0]["current_labels"] == ["Home Agency", "Later Label"]
    assert girls[0]["provenance"]["generation"] == {
        "verification": "INFERRED",
        "source": "debut_year",
    }
    assert girls[0]["provenance"]["status"]["verification"] == "SOURCE_REPORTED"
    assert "verified against official" in body["metadata_note"]
    assert client.get("/api/v1/groups?generation=gen9").status_code == 422


def test_group_detail_members_links_and_404(
    factory: sessionmaker[Session], groups: dict[str, Artist]
) -> None:
    client = _client(factory, make_settings())
    body = client.get(f"/api/v1/groups/{groups['girl'].id}").json()
    assert [(m["name"], m["membership_status"]) for m in body["members"]] == [
        ("Member One", "current"),
        ("Member Two", "former"),
    ]
    assert body["spotify"]["url"] == f"https://open.spotify.com/artist/{spid(1)}"
    assert body["youtube"]["verification"] == "MUSICBRAINZ_LINKED"
    assert body["sources"]["musicbrainz_url"].endswith(mbid(1))
    assert [(r["name"], r["relation_status"]) for r in body["label_relations"]] == [
        ("Later Label", "current"),
        ("Home Agency", "current"),
        ("Former Label", "former"),
    ]
    assert (
        body["label_relations"][2]["musicbrainz_url"] == f"https://musicbrainz.org/label/{mbid(23)}"
    )
    boy = client.get(f"/api/v1/groups/{groups['boy'].id}").json()
    assert boy["current_labels"] == [] and boy["label_relations"] == []
    assert boy["provenance"]["labels"] == {"verification": "MISSING", "source": None}
    missing = client.get("/api/v1/groups/00000000-0000-0000-0000-00000000ffff")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "NOT_FOUND"
    yt = client.get(f"/api/v1/groups/{groups['girl'].id}/youtube").json()
    assert yt["status"] == "DISABLED_PENDING_COMPLIANCE" and yt["videos"] == []


def test_integration_status_never_returns_secrets(
    factory: sessionmaker[Session], groups: dict[str, Artist]
) -> None:
    secrets = ["spotify-secret-value-xyz", "youtube-key-value-xyz", "sync-token-value-xyz"]
    settings = make_settings(
        spotify_client_secret=secrets[0], youtube_api_key=secrets[1], sync_api_token=secrets[2]
    )
    response = _client(factory, settings).get("/api/v1/integrations/status")
    assert response.status_code == 200
    assert not any(s in response.text for s in secrets)
    assert "test-client-id" not in response.text
    body = response.json()
    assert body["youtube"]["status"] == "DISABLED_PENDING_COMPLIANCE"
    assert body["catalog"]["groups"] == 2
    assert body["catalog"]["groups_by_generation"] == {"gen3": 1, "gen4": 1, "gen5": 0}


def test_sync_endpoint_requires_token(factory: sessionmaker[Session]) -> None:
    disabled = _client(factory, make_settings()).post("/api/v1/sync/jobs/catalog_sync")
    assert disabled.status_code == 503

    client = _client(factory, make_settings(sync_api_token="right-token"))
    assert client.post("/api/v1/sync/jobs/catalog_sync").status_code == 401
    bad = client.post("/api/v1/sync/jobs/catalog_sync", headers={"Authorization": "Bearer wrong"})
    assert bad.status_code == 401
    auth = {"Authorization": "Bearer right-token"}
    assert client.post("/api/v1/sync/jobs/youtube_snapshot", headers=auth).status_code == 404
    # catalog_sync is not in SCHEDULER_ENABLED_JOBS here, so the background run is skipped
    ok = client.post("/api/v1/sync/jobs/catalog_sync", headers=auth)
    assert ok.status_code == 202 and ok.json()["job"] == "catalog_sync"


def test_group_detail_lists_a_person_once_per_tenure(factory: sessionmaker[Session]) -> None:
    def member(attributes: list[str], **span: Any) -> dict[str, Any]:
        return {
            "type": "member of band",
            "target-type": "artist",
            "direction": "backward",
            "attributes": attributes,
            "artist": {"id": mbid(11), "name": "Member One", "type": "Person"},
            **span,
        }

    # MusicBrainz: one relation per attribute for the same period, plus a later second tenure
    relations = [
        member(["original", "lead vocals"], begin="2019-01", ended=False),
        member(["original", "task"], begin="2019-01", ended=False),
        member(["original"], begin="2016-01", end="2017-02", ended=True),
    ]
    group = _store(factory, group_payload(relations=relations))
    body = _client(factory, make_settings()).get(f"/api/v1/groups/{group.id}").json()
    assert body["current_member_count"] == 1
    assert [(m["membership_status"], m["begin"], m["attributes"]) for m in body["members"]] == [
        ("current", "2019-01", ["original", "lead vocals", "task"]),
        ("former", "2016-01", ["original"]),
    ]
