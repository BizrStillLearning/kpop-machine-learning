"""Catalog normalization + Spotify/YouTube adapter behaviour against mocked HTTP (no real calls)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import pytest

from app.core.errors import ConfigurationError, IntegrationDisabledError, QuotaExceededError
from app.db.models import Artist
from app.ingestion import normalize as nz
from app.ingestion.catalog_pipeline import (
    CatalogImport,
    default_catalog_queries,
    group_category_from_text,
    normalize_group,
)
from app.integrations.musicbrainz import MusicBrainzClient
from app.integrations.spotify import SpotifyClient
from app.integrations.youtube import QuotaBudget, YouTubeClient, next_quota_reset
from app.schemas.external.musicbrainz import MBArtist
from app.services.groups import generation_for
from app.services.youtube_live import group_youtube
from tests.conftest import make_settings
from tests.helpers import Recorder, mbid, no_sleep, spid

CHANNEL = "UC" + "a" * 22


def group_payload(**overrides: Any) -> dict[str, Any]:
    """Synthetic MusicBrainz artist lookup shaped like `inc=aliases+artist-rels+...`."""
    payload: dict[str, Any] = {
        "id": mbid(1),
        "name": "Test Group",
        "type": "Group",
        "country": "KR",
        "disambiguation": "South Korean girl group",
        "life-span": {"begin": "2019-01-20", "ended": False},
        "aliases": [{"name": "테스트"}, {"name": "Test Group"}],
        "relations": [
            {
                "type": "member of band",
                "target-type": "artist",
                "direction": "backward",
                "begin": "2019-01",
                "ended": False,
                "attributes": ["original"],
                "artist": {"id": mbid(11), "name": "Member One", "type": "Person"},
            },
            {
                "type": "member of band",
                "target-type": "artist",
                "direction": "backward",
                "begin": "2019-01",
                "end": "2021-05",
                "ended": True,
                "artist": {"id": mbid(12), "name": "Member Two", "type": "Person"},
            },
            {  # forward relation: this group is a member of something else -> not a member
                "type": "member of band",
                "target-type": "artist",
                "direction": "forward",
                "artist": {"id": mbid(13), "name": "Parent", "type": "Group"},
            },
            {
                "type": "recording contract",
                "target-type": "label",
                "direction": "forward",
                "begin": "2020-01",
                "ended": False,
                "label": {"id": mbid(21), "name": "Later Label"},
            },
            {
                "type": "recording contract",
                "target-type": "label",
                "direction": "forward",
                "begin": "2019-01",
                "ended": False,
                "label": {"id": mbid(22), "name": "Home Agency"},
            },
            {
                "type": "recording contract",
                "target-type": "label",
                "direction": "forward",
                "begin": "2016-01",
                "end": "2018-12",
                "ended": True,
                "label": {"id": mbid(23), "name": "Former Label"},
            },
            {
                "type": "youtube",
                "target-type": "url",
                "url": {"resource": f"https://www.youtube.com/channel/{CHANNEL}"},
            },
            {
                "type": "free streaming",
                "target-type": "url",
                "url": {"resource": f"https://open.spotify.com/artist/{spid(1)}"},
            },
            {
                "type": "official homepage",
                "target-type": "url",
                "url": {"resource": "https://example.invalid/test-group"},
            },
        ],
    }
    payload.update(overrides)
    return payload


# -- normalization -----------------------------------------------------------------------------
def test_normalize_group_reads_only_sourced_fields() -> None:
    g = normalize_group(MBArtist.model_validate(group_payload()))
    assert g.name == "Test Group"
    assert g.aliases == ("테스트",)
    assert (g.debut_year, g.debut_date, g.ended) == (2019, date(2019, 1, 20), False)
    assert g.group_category == "girl_group"
    assert g.agency_name == "Home Agency"  # earliest active recording contract
    assert g.youtube_channel_id == CHANNEL
    assert g.spotify_artist_id == spid(1)
    assert g.official_url == "https://example.invalid/test-group"
    assert [(m.name, m.ended) for m in g.members] == [("Member One", False), ("Member Two", True)]
    assert g.group_category_source == "musicbrainz_disambiguation"
    # every label relation is kept with its own period; a former label is never "current"
    assert sorted((lb.name, lb.ended, lb.end) for lb in g.labels) == [
        ("Former Label", True, "2018-12"),
        ("Home Agency", False, None),
        ("Later Label", False, None),
    ]


def test_normalize_group_leaves_unknowns_null() -> None:
    g = normalize_group(
        MBArtist.model_validate(
            group_payload(disambiguation=None, relations=[], **{"life-span": {"begin": "2016"}})
        )
    )
    assert g.group_category is None and g.group_category_source is None
    assert g.labels == ()
    assert g.agency_name is None and g.youtube_channel_id is None and g.spotify_artist_id is None
    assert g.debut_year == 2016 and g.debut_date is None  # partial date: no invented day
    assert g.members == ()


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        ([{"name": "girl group", "count": 2}], ("girl_group", "musicbrainz_tag")),
        ([{"name": "Boy Band", "count": 1}], ("boy_group", "musicbrainz_tag")),
        # conflicting community tags: stays unknown instead of picking one
        ([{"name": "girl group", "count": 3}, {"name": "boy group", "count": 1}], (None, None)),
        ([{"name": "girl group", "count": 0}], (None, None)),  # downvoted tag is no evidence
        ([{"name": "k-pop", "count": 5}], (None, None)),
    ],
)
def test_group_category_from_tags_only_when_unambiguous(
    tags: list[dict[str, Any]], expected: tuple[str | None, str | None]
) -> None:
    g = normalize_group(
        MBArtist.model_validate(group_payload(disambiguation="South Korean group", tags=tags))
    )
    assert (g.group_category, g.group_category_source) == expected


def test_group_category_disambiguation_wins_over_tags() -> None:
    payload = group_payload(tags=[{"name": "boy group", "count": 9}])  # text says girl group
    g = normalize_group(MBArtist.model_validate(payload))
    assert (g.group_category, g.group_category_source) == (
        "girl_group",
        "musicbrainz_disambiguation",
    )


def test_normalize_group_rejects_non_groups() -> None:
    with pytest.raises(ValueError):
        normalize_group(MBArtist.model_validate(group_payload(type="Person")))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("South Korean boy group", "boy_group"),
        ("K-pop boy band", "boy_group"),
        ("girl group from Seoul", "girl_group"),
        ("co-ed group", "coed_group"),
        ("South Korean group", None),
        (None, None),
    ],
)
def test_group_category_from_text(text: str | None, expected: str | None) -> None:
    assert group_category_from_text(text) == expected


@pytest.mark.parametrize(
    ("year", "gen"),
    [(2011, None), (2012, "gen3"), (2017, "gen3"), (2018, "gen4"), (2022, "gen4"), (2023, "gen5")],
)
def test_generation_boundaries(year: int, gen: str | None) -> None:
    assert generation_for(year) == gen


def test_url_and_barcode_helpers() -> None:
    assert nz.youtube_channel_id_from_url(f"https://youtube.com/channel/{CHANNEL}/") == CHANNEL
    assert nz.youtube_channel_id_from_url("https://www.youtube.com/@handle") is None
    assert nz.normalize_barcode(" 8804775123456 ") == "8804775123456"
    assert nz.normalize_barcode("none") is None
    assert nz.same_barcode("0880477512345", "880477512345")
    assert not nz.same_barcode(None, "880477512345")


def test_default_catalog_queries_split_by_year() -> None:
    queries = default_catalog_queries(date(2026, 6, 1))
    assert len(queries) == 15
    assert queries[0] == 'type:group AND tag:"k-pop" AND begin:[2012 TO 2013}'


def test_discover_stops_at_musicbrainz_search_depth_cap() -> None:
    def route(request: httpx.Request) -> httpx.Response:
        offset = int(request.url.params["offset"])
        assert offset + 100 <= 500, "must never request beyond MusicBrainz's 500-result cap"
        artists = [
            {
                "id": mbid(offset + i + 1),
                "name": f"G{offset + i}",
                "type": "Group",
                "life-span": {"begin": "2015-01-01"},
            }
            for i in range(100)
        ]
        return httpx.Response(200, json={"count": 900, "offset": offset, "artists": artists})

    rec = Recorder(route)
    client = MusicBrainzClient(make_settings(), http_client=rec.client(), sleep=no_sleep)
    found, total, truncated = CatalogImport(client, None).discover(["q"])  # type: ignore[arg-type]
    assert len(found) == 500 and total == 900 and truncated == ["q"]


# -- Spotify ---------------------------------------------------------------------------------
def _token_or(route: Any) -> Any:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "accounts.spotify.com":
            return httpx.Response(
                200, json={"access_token": "t", "token_type": "Bearer", "expires_in": 3600}
            )
        return route(request)

    return handler


def test_spotify_artist_albums_follows_next_only_on_api_host() -> None:
    base = "https://api.spotify.com/v1"

    def route(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("offset") == "1":
            return httpx.Response(
                200,
                json={"items": [{"id": spid(2), "name": "B"}], "next": "https://evil.invalid/x"},
            )
        return httpx.Response(
            200,
            json={
                "items": [{"id": spid(1), "name": "A"}],
                "next": f"{base}/artists/{spid(9)}/albums?offset=1",
            },
        )

    rec = Recorder(_token_or(route))
    client = SpotifyClient(make_settings(), http_client=rec.client(), sleep=no_sleep)
    assert [a.id for a in client.iter_artist_albums(spid(9))] == [spid(1), spid(2)]
    assert all(r.url.host != "evil.invalid" for r in rec.requests)
    assert rec.requests[1].url.params["include_groups"] == "album,single"


def test_spotify_album_exposes_upc_and_tracks() -> None:
    album = {
        "id": spid(1),
        "name": "A",
        "external_ids": {"upc": "880477512345"},
        "tracks": {
            "items": [
                {"id": spid(31), "track_number": 1, "disc_number": 2},
                {"id": spid(30), "track_number": 1, "disc_number": 1},
            ]
        },
    }
    rec = Recorder(_token_or(lambda _: httpx.Response(200, json=album)))
    client = SpotifyClient(make_settings(), http_client=rec.client(), sleep=no_sleep)
    parsed = client.get_album(spid(1))
    assert parsed.external_ids and parsed.external_ids.upc == "880477512345"
    assert parsed.popularity is None  # removed field stays None, never 0
    assert [t[2] for t in client.album_track_ids(parsed)] == [spid(30), spid(31)]


# -- YouTube ---------------------------------------------------------------------------------
def test_youtube_disabled_without_compliance_flag() -> None:
    with pytest.raises(IntegrationDisabledError):
        YouTubeClient(make_settings(youtube_api_key="k"))


def test_youtube_missing_key_is_a_configuration_error() -> None:
    with pytest.raises(ConfigurationError):
        YouTubeClient(make_settings(youtube_api_key=""), compliance_approved=True)


def test_youtube_quota_exceeded_stops_further_calls_and_hides_key() -> None:
    secret = "test-key-should-not-leak"
    body = {"error": {"code": 403, "message": "quota", "errors": [{"reason": "quotaExceeded"}]}}
    rec = Recorder(lambda _: httpx.Response(403, json=body))
    client = YouTubeClient(
        make_settings(youtube_api_key=secret),
        compliance_approved=True,
        http_client=rec.client(),
        sleep=no_sleep,
        budget=QuotaBudget(100),
    )
    with pytest.raises(QuotaExceededError) as exc:
        client.get_channel(CHANNEL)
    assert secret not in str(exc.value) and secret not in str(exc.value.details)
    with pytest.raises(QuotaExceededError):
        client.get_channel(CHANNEL)
    assert len(rec.requests) == 1  # second call refused locally, no request sent


def test_youtube_rate_limit_is_retried() -> None:
    calls = {"n": 0}

    def route(_: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        return httpx.Response(200, json={"items": []})

    client = YouTubeClient(
        make_settings(youtube_api_key="k"),
        compliance_approved=True,
        http_client=Recorder(route).client(),
        sleep=no_sleep,
        budget=QuotaBudget(100),
    )
    assert client.get_channel(CHANNEL) is None
    assert calls["n"] == 2


def test_quota_budget_limits_and_resets_at_pacific_midnight() -> None:
    now = [datetime(2026, 12, 14, 12, 0, tzinfo=UTC)]
    budget = QuotaBudget(2, now=lambda: now[0])
    budget.spend(1)
    budget.spend(1)
    with pytest.raises(QuotaExceededError):
        budget.spend(1)
    now[0] = next_quota_reset(now[0]) + timedelta(seconds=1)
    budget.spend(1)
    assert budget.snapshot()["used_units"] == 1


def test_group_youtube_is_pending_without_approval_and_sends_nothing() -> None:
    artist = Artist(name="Test Group", youtube_channel_id=CHANNEL)
    res = group_youtube(artist, make_settings(youtube_api_key="k"))
    assert res.status == "DISABLED_PENDING_COMPLIANCE"
    assert res.channel is not None and res.videos == []


def test_group_youtube_live_read_through_filters_foreign_videos() -> None:
    from app.services import youtube_live

    youtube_live.clear_cache()
    vid_own, vid_other = "abcdefghijk", "zyxwvutsrqp"

    def route(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/channels"):
            item = {
                "id": CHANNEL,
                "snippet": {"title": "Test Channel"},
                "contentDetails": {"relatedPlaylists": {"uploads": "UU" + "a" * 22}},
            }
            return httpx.Response(200, json={"items": [item]})
        if path.endswith("/playlistItems"):
            items = [{"contentDetails": {"videoId": v}} for v in (vid_own, vid_other)]
            return httpx.Response(200, json={"items": items})
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "id": vid_own,
                        "snippet": {"title": "MV", "channelId": CHANNEL},
                        "statistics": {"viewCount": "10"},
                    },
                    {"id": vid_other, "snippet": {"title": "Re-upload", "channelId": "UCother"}},
                ]
            },
        )

    settings = make_settings(youtube_api_key="k", youtube_compliance_approved=True)
    rec = Recorder(route)
    yt = YouTubeClient(settings, http_client=rec.client(), sleep=no_sleep, budget=QuotaBudget(10))
    artist = Artist(name="Test Group", youtube_channel_id=CHANNEL)
    res = group_youtube(artist, settings, client=yt)
    assert res.status == "OK" and [v.video_id for v in res.videos] == [vid_own]
    assert res.videos[0].view_count == 10 and res.videos[0].like_count is None
    assert len(rec.requests) == 3  # channels + playlistItems + videos, no search.list
    assert all("search" not in r.url.path for r in rec.requests)
    group_youtube(artist, settings, client=yt)
    assert len(rec.requests) == 3  # served from cache
    youtube_live.clear_cache()
