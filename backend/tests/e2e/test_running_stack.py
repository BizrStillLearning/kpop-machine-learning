"""End-to-end checks against the RUNNING local stack and its REAL database (no mocks).

Run with backend (and optionally frontend) up: `pytest tests/e2e -m e2e`.
URLs: E2E_API_URL (default http://127.0.0.1:8000), E2E_WEB_URL (default http://localhost:3001).
Skipped automatically when the backend is not reachable. Read-only: nothing is written.
"""

from __future__ import annotations

import os
from typing import Any

import httpx
import pytest

pytestmark = pytest.mark.e2e

API = os.environ.get("E2E_API_URL", "http://127.0.0.1:8000").rstrip("/") + "/api/v1"
WEB = os.environ.get("E2E_WEB_URL", "http://localhost:3001").rstrip("/")


def _get(path: str, **params: Any) -> Any:
    response = httpx.get(f"{API}{path}", params=params, timeout=30)
    assert response.status_code == 200, (path, response.status_code, response.text[:300])
    return response.json()


@pytest.fixture(scope="module", autouse=True)
def _backend_up() -> None:
    try:
        httpx.get(f"{API}/health", timeout=5)
    except httpx.HTTPError:
        pytest.skip(f"backend not reachable at {API}")


def test_groups_directory_and_detail_use_the_real_catalog() -> None:
    groups = _get("/groups", limit=5)
    assert groups["total_items"] >= 500
    gen5 = _get("/groups", generation="gen5", limit=100)["items"]
    assert gen5 and all(g["generation"] == "gen5" for g in gen5)
    twice = _get("/groups", search="TWICE")["items"]
    assert any(g["name"] == "TWICE" for g in twice)
    detail = _get(f"/groups/{twice[0]['id']}")
    assert detail["members"], "members should come from MusicBrainz relations"
    albums = _get("/albums", artist_id=detail["id"], limit=100)
    assert albums["total_items"] > 0
    assert {a["artist"]["id"] for a in albums["items"]} == {detail["id"]}


def test_album_catalog_spans_many_groups_not_one() -> None:
    page = _get("/albums", limit=100)
    assert page["total_items"] >= 1000
    artists = {a["artist"]["name"] for a in page["items"]}
    assert len(artists) >= 20, "album catalog must not be limited to a single group"
    assert _get("/groups", has_albums=True, limit=1)["total_items"] >= 300


def test_album_search_and_filters() -> None:
    eps = _get("/albums", release_type="ep", limit=50)["items"]
    assert eps and all(a["release_type"] == "ep" for a in eps)
    y2019 = _get("/albums", release_year=2019, limit=50)["items"]
    assert y2019 and all(a["release_date"].startswith("2019") for a in y2019)
    itzy = _get("/albums", artist="ITZY", limit=50)["items"]
    assert itzy and all("ITZY" in a["artist"]["name"].upper() for a in itzy)
    found = _get("/albums", search=itzy[0]["title"])["items"]
    assert any(a["id"] == itzy[0]["id"] for a in found)


def test_artwork_urls_are_present_and_load() -> None:
    items = _get("/albums", limit=100)["items"]
    with_cover = [a for a in items if a["cover_image_url"]]
    assert len(with_cover) >= len(items) * 0.5
    assert all(
        a["cover_image_source"] in {"cover_art_archive", "spotify", "other"} for a in with_cover
    )
    image = httpx.get(with_cover[0]["cover_image_url"], timeout=30, follow_redirects=True)
    assert image.status_code == 200 and image.headers["content-type"].startswith("image/")


def test_compare_accepts_albums_from_different_groups() -> None:
    items = _get("/albums", limit=100)["items"]
    by_artist: dict[str, str] = {}
    for a in items:
        by_artist.setdefault(a["artist"]["id"], a["id"])
    ids = list(by_artist.values())[:3]
    assert len(ids) == 3
    body = httpx.post(f"{API}/albums/compare", json={"album_ids": ids}, timeout=30).json()
    assert len({a["artist"]["id"] for a in body["albums"]}) == 3


def test_ranking_does_not_force_incomplete_data() -> None:
    body = _get("/rankings/monthly")
    availability = body["availability"]
    if availability["youtube_integration"] != "ENABLED" or body["ranking_run"] is None:
        # Complete Data Default: without both platform signals no album enters the main ranking
        assert body["main_ranking"]["total_items"] == 0
        assert availability["ranking_engine"] in {"BLOCKED_PENDING_DECISIONS", "READY"}


def test_prediction_is_unavailable_not_fake() -> None:
    models = _get("/models/active")
    album_id = _get("/albums", limit=1)["items"][0]["id"]
    response = httpx.post(
        f"{API}/predictions/sales",
        json={"album_id": album_id, "horizons": ["7d", "30d"]},
        timeout=30,
    )
    if all(m.get("status") == "UNAVAILABLE" for m in models["models"]):
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "MODEL_UNAVAILABLE"


@pytest.mark.parametrize(
    "path", ["/", "/groups", "/albums", "/compare", "/rankings", "/predictions"]
)
def test_frontend_pages_render(path: str) -> None:
    try:
        response = httpx.get(f"{WEB}{path}", timeout=120)
    except httpx.HTTPError:
        pytest.skip(f"frontend not reachable at {WEB}")
    assert response.status_code == 200
