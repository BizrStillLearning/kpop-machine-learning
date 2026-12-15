"""Spotify Web API adapter — OAuth 2.0 Client Credentials Flow with in-memory token cache.

Uses only single-object endpoints (`GET /albums/{id}`, `GET /artists/{id}`); the batch
"Get Several ..." endpoints were removed in the February 2026 changelog.
"""

from __future__ import annotations

import base64
import threading
import time
from collections.abc import Callable, Iterator
from typing import Any

import httpx
from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import ConfigurationError, ExternalAPIError
from app.integrations.http import RetryPolicy, send_with_retry
from app.schemas.external.spotify import (
    SpotifyAlbum,
    SpotifyAlbumPage,
    SpotifyArtist,
    SpotifySimpleAlbum,
    SpotifyToken,
    SpotifyTrackPage,
)

SOURCE = "spotify"
TOKEN_EXPIRY_MARGIN_SECONDS = 60
MAX_PAGES = 20  # hard stop for paging loops


class SpotifyTokenManager:
    def __init__(
        self,
        settings: Settings,
        client: httpx.Client,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not settings.spotify_configured:
            raise ConfigurationError("SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET are required")
        if settings.spotify_client_id == settings.spotify_client_secret.get_secret_value():
            # Seen in practice: the Client ID pasted into both fields -> HTTP 400 invalid_client.
            raise ConfigurationError(
                "SPOTIFY_CLIENT_SECRET equals SPOTIFY_CLIENT_ID; copy the Client Secret from the "
                "Spotify Developer Dashboard"
            )
        self._settings = settings
        self._client = client
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._token: str | None = None
        self._expires_at = 0.0

    def get(self) -> str:
        with self._lock:
            if self._token is None or self._clock() >= self._expires_at:
                self._refresh()
            assert self._token is not None
            return self._token

    def invalidate(self) -> None:
        with self._lock:
            self._token = None

    def _refresh(self) -> None:
        raw = (
            f"{self._settings.spotify_client_id}:"
            f"{self._settings.spotify_client_secret.get_secret_value()}"
        )
        auth_header = "Basic " + base64.b64encode(raw.encode()).decode()
        response = send_with_retry(
            self._client,
            lambda: self._client.build_request(
                "POST",
                self._settings.spotify_accounts_url,
                data={"grant_type": "client_credentials"},
                headers={"Authorization": auth_header},
            ),
            source=SOURCE,
            policy=RetryPolicy(max_retries=self._settings.http_max_retries),
            sleep=self._sleep,
        )
        try:
            token = SpotifyToken.model_validate(response.json())
        except (ValueError, ValidationError) as exc:
            raise ExternalAPIError("spotify: invalid token response", source=SOURCE) from exc
        self._token = token.access_token
        lifetime = max(token.expires_in - TOKEN_EXPIRY_MARGIN_SECONDS, 1)
        self._expires_at = self._clock() + lifetime


class SpotifyClient:
    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.Client | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._base = settings.spotify_api_base_url.rstrip("/")
        self._client = http_client or httpx.Client(timeout=settings.http_timeout_seconds)
        self._tokens = SpotifyTokenManager(settings, self._client, clock=clock, sleep=sleep)
        self._policy = RetryPolicy(max_retries=settings.http_max_retries)
        self._sleep = sleep

    def close(self) -> None:
        self._client.close()

    def _get(self, path: str) -> dict[str, Any]:
        # Paging `next` links are absolute; only follow ones that point at the configured API.
        url = path if path.startswith(f"{self._base}/") else f"{self._base}/{path.lstrip('/')}"
        for attempt in range(2):  # second attempt only after a 401 (expired/revoked token)
            token = self._tokens.get()
            try:
                response = send_with_retry(
                    self._client,
                    lambda t=token: self._client.build_request(  # type: ignore[misc]
                        "GET", url, headers={"Authorization": f"Bearer {t}"}
                    ),
                    source=SOURCE,
                    policy=self._policy,
                    sleep=self._sleep,
                )
            except ExternalAPIError as exc:
                if exc.http_status == 401 and attempt == 0:
                    self._tokens.invalidate()
                    continue
                raise
            try:
                data = response.json()
            except ValueError as exc:
                raise ExternalAPIError("spotify: invalid JSON", source=SOURCE) from exc
            if not isinstance(data, dict):
                raise ExternalAPIError("spotify: unexpected payload", source=SOURCE)
            return data
        raise ExternalAPIError("spotify: unauthorized", source=SOURCE, http_status=401)

    @staticmethod
    def _parse(model: type[Any], data: dict[str, Any]) -> Any:
        try:
            return model.model_validate(data)
        except ValidationError as exc:
            raise ExternalAPIError(
                f"spotify: payload failed validation ({model.__name__})",
                source=SOURCE,
                details=exc.errors(include_url=False)[:5],
            ) from exc

    def get_album(self, spotify_album_id: str) -> SpotifyAlbum:
        return self._parse(SpotifyAlbum, self._get(f"albums/{spotify_album_id}"))

    def get_artist(self, spotify_artist_id: str) -> SpotifyArtist:
        return self._parse(SpotifyArtist, self._get(f"artists/{spotify_artist_id}"))

    def iter_artist_albums(
        self, spotify_artist_id: str, *, max_pages: int = MAX_PAGES
    ) -> Iterator[SpotifySimpleAlbum]:
        """Albums + singles/EPs of an artist (Get Artist's Albums is still available)."""
        path: str | None = f"artists/{spotify_artist_id}/albums?include_groups=album,single"
        for _ in range(max_pages):
            if path is None:
                return
            page: SpotifyAlbumPage = self._parse(SpotifyAlbumPage, self._get(path))
            yield from page.items
            path = page.next if page.next and page.next.startswith(f"{self._base}/") else None

    def album_track_ids(self, album: SpotifyAlbum) -> list[tuple[int, int, str]]:
        """All (disc, track, id) of an album, following the tracks paging when needed."""
        page = album.tracks
        found: list[tuple[int, int, str]] = []
        for _ in range(MAX_PAGES):
            if page is None:
                break
            found += [(t.disc_number, t.track_number, t.id) for t in page.items]
            if not page.next or not page.next.startswith(f"{self._base}/"):
                break
            page = self._parse(SpotifyTrackPage, self._get(page.next))
        return sorted(found)
