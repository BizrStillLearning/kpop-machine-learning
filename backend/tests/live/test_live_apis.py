"""Real Spotify / YouTube / Apple Music API smoke tests. Skipped unless credentials are set in `.env`.

Run: `pytest tests/live -m live -s`. They send a handful of real requests (YouTube: 2 quota units;
Apple Music: every page of the KR and ID album charts) and never print credential values. Nothing
is written to any database. The Apple Music test prints a counts-only report per storefront.
"""

from __future__ import annotations

import json

import httpx
import pytest

from app.core.config import Settings
from app.integrations.apple_music import AppleMusicClient
from app.integrations.spotify import SpotifyClient
from app.integrations.youtube import QuotaBudget, YouTubeClient
from tests.helpers import chart_report

pytestmark = pytest.mark.live

settings = Settings()  # reads the real .env (values stay inside SecretStr)
# Public IDs used only as probes (the ITZY artist/channel IDs from MusicBrainz URL relations).
SPOTIFY_PROBE_ARTIST = "2KC9Qb60EaY0kW4eH68vr3"
YOUTUBE_PROBE_CHANNEL = "UCDhM2k2Cua-JdobAh5moMFg"


@pytest.mark.skipif(not settings.spotify_configured, reason="SPOTIFY_CLIENT_ID/SECRET not set")
def test_spotify_live_artist_and_albums() -> None:
    client = SpotifyClient(settings)
    try:
        artist = client.get_artist(SPOTIFY_PROBE_ARTIST)
        assert artist.id == SPOTIFY_PROBE_ARTIST and artist.name
        first = next(client.iter_artist_albums(SPOTIFY_PROBE_ARTIST, max_pages=1))
        album = client.get_album(first.id)
        assert album.id == first.id
    finally:
        client.close()


@pytest.mark.skipif(
    not settings.youtube_api_key.get_secret_value(), reason="YOUTUBE_API_KEY not set"
)
def test_youtube_live_channel_lookup() -> None:
    # Explicit opt-in for this verification call only; it does not enable the app feature.
    client = YouTubeClient(settings, compliance_approved=True, budget=QuotaBudget(5))
    try:
        channel = client.get_channel(YOUTUBE_PROBE_CHANNEL)
        assert channel is not None and channel.id == YOUTUBE_PROBE_CHANNEL
        uploads = channel.content_details.related_playlists.uploads  # type: ignore[union-attr]
        assert uploads and client.list_upload_ids(uploads, 1)
    finally:
        client.close()


@pytest.mark.skipif(not settings.apple_music_configured, reason="APPLE_MUSIC_* not set")
@pytest.mark.parametrize("storefront", ["kr", "id"])
def test_apple_music_live_full_album_chart(storefront: str) -> None:
    """Whole chart with the app's limit/max_pages (an incomplete chart raises). No DB writes."""
    pages = {"n": 0}

    def count_page(response: httpx.Response) -> None:
        if response.is_success:  # retried attempts are not pages
            pages["n"] += 1

    http = httpx.Client(
        timeout=settings.http_timeout_seconds, event_hooks={"response": [count_page]}
    )
    client = AppleMusicClient(settings, http_client=http)
    try:
        items = client.album_chart(
            storefront,
            limit=settings.apple_music_chart_limit,
            max_pages=settings.apple_music_max_pages,
        )
    finally:
        client.close()
    report = chart_report(storefront, pages["n"], items)
    line = json.dumps(report)
    for private in (settings.apple_music_private_key_path, "Bearer", "PRIVATE KEY"):
        assert private not in line
    print(f"apple_music chart report: {line}")  # shown with `pytest -s`

    assert items and [i.position for i in items] == list(range(1, len(items) + 1))
    first = items[0].album
    assert first.type == "albums" and first.attributes is not None
    assert first.attributes.name and first.attributes.artist_name
