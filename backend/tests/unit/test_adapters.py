"""External API adapters against mocked HTTP responses (no production API calls)."""

from __future__ import annotations

import base64

import httpx
import pytest

from app.core.errors import ConfigurationError, ExternalAPIError, IntegrationDisabledError
from app.integrations.musicbrainz import MusicBrainzClient
from app.integrations.spotify import SpotifyClient
from app.integrations.youtube import YouTubeClient
from tests.conftest import make_settings
from tests.helpers import Recorder, mbid, no_sleep, spid


# -- MusicBrainz -------------------------------------------------------------------------------
def test_musicbrainz_requires_user_agent() -> None:
    with pytest.raises(ConfigurationError):
        MusicBrainzClient(make_settings(musicbrainz_user_agent=""))


def test_musicbrainz_sends_user_agent_json_and_rate_limits() -> None:
    rec = Recorder(lambda _: httpx.Response(200, json={"id": mbid(1), "name": "Test Artist"}))
    sleeps: list[float] = []
    client = MusicBrainzClient(make_settings(), http_client=rec.client(), sleep=sleeps.append)
    client.get_artist(mbid(1))
    client.get_artist(mbid(1))
    req = rec.requests[0]
    assert req.headers["User-Agent"] == "KpopMLTests/0.0 ( tests@example.invalid )"
    assert req.url.params["fmt"] == "json"
    assert req.url.params["inc"] == "url-rels"
    # second request had to wait to respect 1 req/s
    assert sleeps and sleeps[0] > 0.5


def test_musicbrainz_release_group_pagination() -> None:
    def route(request: httpx.Request) -> httpx.Response:
        offset = int(request.url.params["offset"])
        groups = [{"id": mbid(100 + offset + i), "title": f"G{offset + i}"} for i in range(2)]
        if offset >= 2:
            groups = groups[:1]
        return httpx.Response(
            200,
            json={
                "release-group-count": 3,
                "release-group-offset": offset,
                "release-groups": groups,
            },
        )

    rec = Recorder(route)
    client = MusicBrainzClient(make_settings(), http_client=rec.client(), sleep=no_sleep)
    groups = list(client.iter_release_groups(mbid(1), ["album", "ep"]))
    assert [g.title for g in groups] == ["G0", "G1", "G2"]
    assert rec.requests[0].url.params["type"] == "album|ep"
    assert len(rec.requests) == 2


def test_musicbrainz_retries_503() -> None:
    responses = iter([httpx.Response(503), httpx.Response(200, json={"id": mbid(1), "name": "A"})])
    rec = Recorder(lambda _: next(responses))
    client = MusicBrainzClient(make_settings(), http_client=rec.client(), sleep=no_sleep)
    assert client.get_artist(mbid(1)).name == "A"
    assert len(rec.requests) == 2


def test_musicbrainz_invalid_payload_raises() -> None:
    rec = Recorder(lambda _: httpx.Response(200, json={"unexpected": True}))
    client = MusicBrainzClient(make_settings(), http_client=rec.client(), sleep=no_sleep)
    with pytest.raises(ExternalAPIError, match="validation"):
        client.get_artist(mbid(1))


# -- Spotify -----------------------------------------------------------------------------------
class SpotifyFake:
    def __init__(self) -> None:
        self.token_calls = 0
        self.api_status: list[int] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "accounts.spotify.com":
            self.token_calls += 1
            return httpx.Response(
                200,
                json={
                    "access_token": f"tok{self.token_calls}",
                    "token_type": "Bearer",
                    "expires_in": 3600,
                },
            )
        if self.api_status:
            status = self.api_status.pop(0)
            if status != 200:
                return httpx.Response(status, headers={"Retry-After": "1"})
        return httpx.Response(200, json={"id": spid(1), "name": "Test Album", "total_tracks": 5})


def _spotify(fake: SpotifyFake, clock: list[float]) -> tuple[SpotifyClient, Recorder]:
    rec = Recorder(fake)
    client = SpotifyClient(
        make_settings(), http_client=rec.client(), clock=lambda: clock[0], sleep=no_sleep
    )
    return client, rec


def test_spotify_requires_credentials() -> None:
    with pytest.raises(ConfigurationError):
        SpotifyClient(make_settings(spotify_client_id="", spotify_client_secret=""))


def test_spotify_client_credentials_and_token_cache() -> None:
    fake, clock = SpotifyFake(), [0.0]
    client, rec = _spotify(fake, clock)
    client.get_album(spid(1))
    client.get_album(spid(1))
    assert fake.token_calls == 1
    token_req = rec.requests[0]
    expected = base64.b64encode(b"test-client-id:test-client-secret").decode()
    assert token_req.headers["Authorization"] == f"Basic {expected}"
    assert b"grant_type=client_credentials" in token_req.content
    assert rec.requests[1].headers["Authorization"] == "Bearer tok1"


def test_spotify_token_refreshes_after_expiry() -> None:
    fake, clock = SpotifyFake(), [0.0]
    client, _ = _spotify(fake, clock)
    client.get_album(spid(1))
    clock[0] = 3600.0  # beyond expires_in minus safety margin
    client.get_album(spid(1))
    assert fake.token_calls == 2


def test_spotify_401_invalidates_token_and_retries_once() -> None:
    fake, clock = SpotifyFake(), [0.0]
    fake.api_status = [401]
    client, rec = _spotify(fake, clock)
    assert client.get_album(spid(1)).name == "Test Album"
    assert fake.token_calls == 2
    assert rec.requests[-1].headers["Authorization"] == "Bearer tok2"


def test_spotify_429_is_retried() -> None:
    fake, clock = SpotifyFake(), [0.0]
    fake.api_status = [429]
    client, _ = _spotify(fake, clock)
    assert client.get_album(spid(1)).total_tracks == 5


def test_spotify_missing_popularity_and_followers_parse_as_none() -> None:
    def route(request: httpx.Request) -> httpx.Response:
        if request.url.host == "accounts.spotify.com":
            return httpx.Response(
                200, json={"access_token": "t", "token_type": "Bearer", "expires_in": 3600}
            )
        return httpx.Response(200, json={"id": spid(2), "name": "Test Artist"})

    client = SpotifyClient(make_settings(), http_client=Recorder(route).client(), sleep=no_sleep)
    artist = client.get_artist(spid(2))
    assert artist.popularity is None
    assert artist.followers_total is None


# -- YouTube (DISABLED) ------------------------------------------------------------------------
def test_youtube_client_refuses_without_compliance_approval() -> None:
    with pytest.raises(IntegrationDisabledError):
        YouTubeClient(make_settings(youtube_api_key="k"))


def test_youtube_adapter_batches_and_marks_missing_videos_unavailable() -> None:
    ids = [f"vid{n:08d}" for n in range(51)]

    def route(request: httpx.Request) -> httpx.Response:
        requested = request.url.params["id"].split(",")
        items = [
            {"id": v, "statistics": {"viewCount": "10", "likeCount": "2"}}
            for v in requested
            if v != "vid00000003"
        ]
        return httpx.Response(200, json={"items": items})

    rec = Recorder(route)
    client = YouTubeClient(
        make_settings(youtube_api_key="k"),
        compliance_approved=True,
        http_client=rec.client(),
        sleep=no_sleep,
    )
    results = client.fetch_video_statistics(ids)
    assert len(rec.requests) == 2  # 50 + 1
    missing = next(r for r in results if r.video_id == "vid00000003")
    assert missing.available is False and missing.statistics is None
    ok = results[0]
    assert ok.statistics is not None
    assert ok.statistics.view_count == 10
    assert ok.statistics.comment_count is None  # hidden counter stays None, never 0


def test_youtube_rejects_invalid_ids() -> None:
    client = YouTubeClient(
        make_settings(youtube_api_key="k"), compliance_approved=True, http_client=httpx.Client()
    )
    with pytest.raises(ValueError):
        client.fetch_video_statistics(["bad"])
