"""Apple Music adapter (developer token, album charts, paging, errors) against mocked HTTP.

The EC key is generated per test run (SYNTHETIC); no real Apple credential is used.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import jwt
import pytest

from app.core.errors import ConfigurationError, ExternalAPIError, ExternalNotFoundError
from app.integrations.apple_music import (
    TOKEN_LIFETIME_SECONDS,
    TOKEN_RENEW_MARGIN_SECONDS,
    AppleMusicClient,
    AppleMusicTokenProvider,
    ChartAlbum,
)
from app.integrations.spotify import SpotifyTokenManager
from app.schemas.external.apple_music import AMAlbum
from tests.conftest import make_settings
from tests.helpers import Recorder, chart_report, no_sleep

TEAM, KID = "TEAMID1234", "KEYID12345"


def settings_for(path: Path | str, **kw: Any):  # type: ignore[no-untyped-def]
    return make_settings(
        apple_music_team_id=TEAM,
        apple_music_key_id=KID,
        apple_music_private_key_path=str(path),
        **kw,
    )


def album(n: int, upc: str | None = None) -> dict[str, Any]:
    attrs: dict[str, Any] = {
        "name": f"Chart Album {n}",
        "artistName": "Test Artist",
        "releaseDate": "2026-11-0" + str(n % 9 + 1),
        "artwork": {"url": "https://example.invalid/{w}x{h}bb.jpg", "width": 3000, "height": 3000},
        "url": f"https://music.apple.com/kr/album/{n}",
        "isSingle": False,
        "isCompilation": False,
        "trackCount": 6,
        "genreNames": ["K-Pop"],
    }
    if upc:
        attrs["upc"] = upc
    return {
        "id": str(1000 + n),
        "type": "albums",
        "href": f"/v1/catalog/kr/albums/{n}",
        "attributes": attrs,
    }


def chart_page(albums: list[dict[str, Any]], next_: str | None = None) -> dict[str, Any]:
    chart: dict[str, Any] = {"chart": "most-played", "name": "Top Albums", "data": albums}
    if next_:
        chart["next"] = next_
    return {"results": {"albums": [chart], "songs": [], "playlists": [], "music-videos": []}}


# -- developer token -----------------------------------------------------------------------------
def test_developer_token_is_es256_with_kid_iss_and_bounded_exp(key_pair: tuple[Path, Any]) -> None:
    path, public = key_pair
    provider = AppleMusicTokenProvider(settings_for(path), clock=lambda: 1_800_000_000.0)
    token = provider.get()
    assert jwt.get_unverified_header(token) == {"alg": "ES256", "kid": KID, "typ": "JWT"}
    claims = jwt.decode(
        token, public, algorithms=["ES256"], options={"verify_exp": False, "verify_iat": False}
    )
    assert claims["iss"] == TEAM and claims["iat"] == 1_800_000_000
    assert 0 < claims["exp"] - claims["iat"] <= 15_777_000  # Apple's documented maximum
    assert provider.get() == token  # cached until close to expiry


def test_missing_or_bad_key_is_a_configuration_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError):
        AppleMusicTokenProvider(make_settings())  # nothing configured
    with pytest.raises(ConfigurationError):
        AppleMusicTokenProvider(settings_for(tmp_path / "missing.p8")).get()
    bad = tmp_path / "bad.p8"
    bad.write_text("not a key", encoding="utf-8")
    with pytest.raises(ConfigurationError):
        AppleMusicTokenProvider(settings_for(bad)).get()


# -- charts --------------------------------------------------------------------------------------
def test_album_chart_requests_albums_and_follows_next(key_pair: tuple[Path, Any]) -> None:
    def route(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"].startswith("Bearer ")
        if request.url.params.get("offset") == "2":
            return httpx.Response(200, json=chart_page([album(3)]))
        assert request.url.path == "/v1/catalog/kr/charts"
        assert dict(request.url.params) == {"types": "albums", "chart": "most-played", "limit": "2"}
        return httpx.Response(
            200,
            json=chart_page(
                [album(1), album(2)],
                "/v1/catalog/kr/charts?chart=most-played&limit=2&offset=2&types=albums",
            ),
        )

    rec = Recorder(route)
    client = AppleMusicClient(settings_for(key_pair[0]), http_client=rec.client(), sleep=no_sleep)
    items = client.album_chart("kr", limit=2)
    assert [(i.position, i.album.id, i.chart_name) for i in items] == [
        (1, "1001", "Top Albums"),
        (2, "1002", "Top Albums"),
        (3, "1003", "Top Albums"),
    ]
    assert len(rec.requests) == 2


def _paged(pages: int, *, missing_from: int | None = None):  # type: ignore[no-untyped-def]
    """Route serving `pages` pages linked by `next`; pages >= missing_from lack the chart."""

    def route(request: httpx.Request) -> httpx.Response:
        n = int(request.url.params.get("offset", "0"))
        if missing_from is not None and n >= missing_from:
            return httpx.Response(200, json={"results": {"albums": []}})
        next_ = f"/v1/catalog/kr/charts?offset={n + 1}&types=albums" if n + 1 < pages else None
        return httpx.Response(200, json=chart_page([album(n + 1)], next_))

    return Recorder(route)


def test_album_chart_fails_when_next_remains_at_max_pages(key_pair: tuple[Path, Any]) -> None:
    rec = _paged(4)
    client = AppleMusicClient(settings_for(key_pair[0]), http_client=rec.client(), sleep=no_sleep)
    with pytest.raises(ExternalAPIError, match="APPLE_MUSIC_MAX_PAGES"):
        client.album_chart("kr", max_pages=3)
    assert len(rec.requests) == 3  # never requests beyond the limit


def test_album_chart_ending_exactly_at_max_pages_is_complete(key_pair: tuple[Path, Any]) -> None:
    rec = _paged(3)
    client = AppleMusicClient(settings_for(key_pair[0]), http_client=rec.client(), sleep=no_sleep)
    assert [i.position for i in client.album_chart("kr", max_pages=3)] == [1, 2, 3]


def test_album_chart_fails_when_a_followed_page_lacks_the_chart(
    key_pair: tuple[Path, Any],
) -> None:
    rec = _paged(3, missing_from=1)
    client = AppleMusicClient(settings_for(key_pair[0]), http_client=rec.client(), sleep=no_sleep)
    with pytest.raises(ExternalAPIError, match="page 2 .* missing"):
        client.album_chart("kr")


def test_next_link_to_another_host_is_rejected(key_pair: tuple[Path, Any]) -> None:
    route = Recorder(
        lambda _: httpx.Response(200, json=chart_page([album(1)], "https://evil.invalid/v1/x"))
    )
    client = AppleMusicClient(settings_for(key_pair[0]), http_client=route.client(), sleep=no_sleep)
    with pytest.raises(ExternalAPIError, match="unexpected next link"):
        client.album_chart("kr")
    assert len(route.requests) == 1


@pytest.mark.parametrize(
    ("status", "error_type", "text"),
    [(403, ExternalAPIError, "HTTP 403"), (404, ExternalNotFoundError, "resource not found")],
)
def test_apple_error_code_is_in_the_message_and_secrets_are_not(
    key_pair: tuple[Path, Any], status: int, error_type: type[ExternalAPIError], text: str
) -> None:
    body = {"errors": [{"id": "X", "title": "t", "detail": "d", "status": str(status),
                        "code": f"{status}00"}]}  # fmt: skip
    rec = Recorder(lambda _: httpx.Response(status, json=body))
    client = AppleMusicClient(settings_for(key_pair[0]), http_client=rec.client(), sleep=no_sleep)
    with pytest.raises(error_type) as info:
        client.album_chart("kr")
    message = str(info.value)
    assert text in message and f"Apple error code {status}00" in message
    token = rec.requests[0].headers["Authorization"].removeprefix("Bearer ")
    assert token not in message and "PRIVATE KEY" not in message
    assert len(rec.requests) == 1  # 403/404 are not retried


def test_error_without_apple_code_keeps_the_plain_message(key_pair: tuple[Path, Any]) -> None:
    rec = Recorder(lambda _: httpx.Response(403, text="Forbidden"))
    client = AppleMusicClient(settings_for(key_pair[0]), http_client=rec.client(), sleep=no_sleep)
    with pytest.raises(ExternalAPIError) as info:
        client.album_chart("kr")
    assert str(info.value) == "apple_music: HTTP 403"


def test_timeout_is_retried_then_raises(key_pair: tuple[Path, Any]) -> None:
    def route(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    rec = Recorder(route)
    client = AppleMusicClient(
        settings_for(key_pair[0], http_max_retries=2), http_client=rec.client(), sleep=no_sleep
    )
    with pytest.raises(ExternalAPIError, match="network error after 3 attempt"):
        client.album_chart("kr")
    assert len(rec.requests) == 3


def test_token_is_renewed_close_to_expiry(key_pair: tuple[Path, Any]) -> None:
    now = {"t": 1_800_000_000.0}
    provider = AppleMusicTokenProvider(settings_for(key_pair[0]), clock=lambda: now["t"])
    first = provider.get()
    now["t"] += TOKEN_LIFETIME_SECONDS - TOKEN_RENEW_MARGIN_SECONDS - 1
    assert provider.get() == first  # still outside the renewal margin
    now["t"] += 1
    assert provider.get() != first


def test_retries_429_then_succeeds_and_renews_token_once_on_401(
    key_pair: tuple[Path, Any],
) -> None:
    calls = {"n": 0}

    def route(_: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "1"})
        if calls["n"] == 2:
            return httpx.Response(401, json={"errors": [{"status": "401"}]})
        return httpx.Response(200, json=chart_page([album(1)]))

    client = AppleMusicClient(
        settings_for(key_pair[0]), http_client=Recorder(route).client(), sleep=no_sleep
    )
    assert len(client.album_chart("id")) == 1 and calls["n"] == 3


def test_server_error_and_bad_payload_raise(key_pair: tuple[Path, Any]) -> None:
    client = AppleMusicClient(
        settings_for(key_pair[0], http_max_retries=0),
        http_client=Recorder(lambda _: httpx.Response(500, json={"errors": []})).client(),
        sleep=no_sleep,
    )
    with pytest.raises(ExternalAPIError):
        client.album_chart("kr")
    client = AppleMusicClient(
        settings_for(key_pair[0]),
        http_client=Recorder(lambda _: httpx.Response(200, json={"data": []})).client(),
        sleep=no_sleep,
    )
    with pytest.raises(ExternalAPIError):
        client.album_chart("kr")


# -- Spotify configuration guard ---------------------------------------------------------------
def test_spotify_secret_equal_to_client_id_is_rejected_before_any_request() -> None:
    same = make_settings(spotify_client_id="a" * 32, spotify_client_secret="a" * 32)
    with pytest.raises(ConfigurationError, match="equals SPOTIFY_CLIENT_ID"):
        SpotifyTokenManager(same, httpx.Client(transport=httpx.MockTransport(lambda r: None)))  # type: ignore[arg-type,return-value]


# -- live chart report (used by tests/live) ------------------------------------------------------
def test_chart_report_counts_pages_entries_duplicates_and_upc_share() -> None:
    raw = [album(1, upc="880000000001"), album(2), album(1, upc="880000000001"), album(3)]
    items = [ChartAlbum(n, "most-played", "Top Albums", AMAlbum.model_validate(a)) for n, a in
             enumerate(raw, 1)]  # fmt: skip
    report = chart_report("kr", 2, items)
    assert report == {
        "storefront": "kr",
        "pages": 2,
        "entries": 4,
        "duplicate_ids": 1,
        "upc_pct": 50.0,
    }
    assert set(report) == {"storefront", "pages", "entries", "duplicate_ids", "upc_pct"}
    assert chart_report("id", 1, [])["upc_pct"] is None  # no entries: share unknown, not 0
