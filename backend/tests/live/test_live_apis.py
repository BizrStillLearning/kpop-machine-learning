"""Real Spotify / YouTube / Apple Music API smoke tests. Skipped unless credentials are set in `.env`.

Run: `pytest tests/live -m live`. They send a handful of real requests (YouTube: 2 quota units)
and never print credential values. Nothing is written to any database.
"""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.integrations.apple_music import AppleMusicClient
from app.integrations.spotify import SpotifyClient
from app.integrations.youtube import QuotaBudget, YouTubeClient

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
def test_apple_music_live_album_chart(storefront: str) -> None:
    client = AppleMusicClient(settings)
    try:
        items = client.album_chart(storefront, limit=10, max_pages=1)
    finally:
        client.close()
    assert items and items[0].position == 1
    first = items[0].album
    assert first.type == "albums" and first.attributes is not None
    assert first.attributes.name and first.attributes.artist_name
