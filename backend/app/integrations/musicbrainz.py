"""MusicBrainz ws/2 adapter (official API, JSON).

- Sends a descriptive User-Agent (required by MusicBrainz).
- Enforces at most one request per second via :class:`MinIntervalRateLimiter`.
- Retries 503/429/5xx with backoff; a 503 also pushes the rate limiter back.
- Browse endpoints are paginated with `limit`/`offset`.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from typing import Any

import httpx
from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import ConfigurationError, ExternalAPIError
from app.core.rate_limit import MinIntervalRateLimiter
from app.integrations.http import RetryPolicy, send_with_retry
from app.schemas.external.musicbrainz import (
    MBArtist,
    MBArtistSearch,
    MBRelease,
    MBReleaseBrowse,
    MBReleaseGroup,
    MBReleaseGroupBrowse,
)

SOURCE = "musicbrainz"
PAGE_SIZE = 100  # MusicBrainz browse maximum


class MusicBrainzClient:
    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.Client | None = None,
        limiter: MinIntervalRateLimiter | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not settings.musicbrainz_user_agent:
            raise ConfigurationError(
                "MUSICBRAINZ_USER_AGENT is required, e.g. 'KpopML/0.1.0 ( you@example.com )'"
            )
        self._base = settings.musicbrainz_base_url.rstrip("/")
        self._client = http_client or httpx.Client(timeout=settings.http_timeout_seconds)
        self._headers = {
            "User-Agent": settings.musicbrainz_user_agent,
            "Accept": "application/json",
        }
        self._limiter = limiter or MinIntervalRateLimiter(
            settings.musicbrainz_min_interval_seconds, sleep=sleep
        )
        self._policy = RetryPolicy(max_retries=settings.http_max_retries, backoff_base=2.0)
        self._sleep = sleep

    def close(self) -> None:
        self._client.close()

    # -- low level ---------------------------------------------------------------------------
    def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._base}/{path.lstrip('/')}"
        query = {**params, "fmt": "json"}

        def on_retry(response: httpx.Response | None, delay: float) -> None:
            if response is not None and response.status_code in (429, 503):
                self._limiter.penalize(delay)

        response = send_with_retry(
            self._client,
            lambda: self._client.build_request("GET", url, params=query, headers=self._headers),
            source=SOURCE,
            policy=self._policy,
            sleep=self._sleep,
            before_attempt=self._limiter.acquire,
            on_retryable=on_retry,
        )
        try:
            data = response.json()
        except ValueError as exc:
            raise ExternalAPIError("musicbrainz: invalid JSON", source=SOURCE) from exc
        if not isinstance(data, dict):
            raise ExternalAPIError("musicbrainz: unexpected payload", source=SOURCE)
        return data

    @staticmethod
    def _parse(model: type[Any], data: dict[str, Any]) -> Any:
        try:
            return model.model_validate(data)
        except ValidationError as exc:
            raise ExternalAPIError(
                f"musicbrainz: payload failed validation ({model.__name__})",
                source=SOURCE,
                details=exc.errors(include_url=False)[:5],
            ) from exc

    # -- public API --------------------------------------------------------------------------
    def get_artist(self, mbid: str) -> MBArtist:
        return self._parse(MBArtist, self._get(f"artist/{mbid}", {"inc": "url-rels"}))

    def get_artist_catalog(self, mbid: str) -> MBArtist:
        """Artist with aliases plus artist (members), label (contracts) and URL relations."""
        return self._parse(
            MBArtist,
            self._get(f"artist/{mbid}", {"inc": "aliases+artist-rels+label-rels+url-rels+tags"}),
        )

    def search_artists(self, query: str, *, offset: int = 0) -> MBArtistSearch:
        """Lucene artist search, one page of up to PAGE_SIZE results."""
        return self._parse(
            MBArtistSearch,
            self._get("artist", {"query": query, "limit": PAGE_SIZE, "offset": offset}),
        )

    def iter_release_groups(self, artist_mbid: str, types: list[str]) -> Iterator[MBReleaseGroup]:
        offset = 0
        while True:
            params: dict[str, Any] = {
                "artist": artist_mbid,
                "limit": PAGE_SIZE,
                "offset": offset,
                "inc": "artist-credits",
            }
            if types:
                params["type"] = "|".join(types)
            page: MBReleaseGroupBrowse = self._parse(
                MBReleaseGroupBrowse, self._get("release-group", params)
            )
            yield from page.release_groups
            offset += len(page.release_groups)
            if not page.release_groups or offset >= page.release_group_count:
                return

    def list_official_releases(self, release_group_mbid: str) -> list[MBRelease]:
        releases: list[MBRelease] = []
        offset = 0
        while True:
            page: MBReleaseBrowse = self._parse(
                MBReleaseBrowse,
                self._get(
                    "release",
                    {
                        "release-group": release_group_mbid,
                        "status": "official",
                        "inc": "media",
                        "limit": PAGE_SIZE,
                        "offset": offset,
                    },
                ),
            )
            releases.extend(page.releases)
            offset += len(page.releases)
            if not page.releases or offset >= page.release_count:
                return releases

    def iter_artist_releases(self, artist_mbid: str, types: list[str]) -> Iterator[MBRelease]:
        """Official releases credited to an artist, with release group, tracks, URL relations and
        Cover Art Archive flags in one paged browse (MusicBrainz may return < PAGE_SIZE items
        per page when tracks are included, so paging follows the returned count)."""
        offset = 0
        while True:
            params: dict[str, Any] = {
                "artist": artist_mbid,
                "status": "official",
                "inc": "release-groups+media+recordings+url-rels+artist-credits",
                "limit": PAGE_SIZE,
                "offset": offset,
            }
            if types:
                params["type"] = "|".join(types)
            page: MBReleaseBrowse = self._parse(MBReleaseBrowse, self._get("release", params))
            yield from page.releases
            offset += len(page.releases)
            if not page.releases or offset >= page.release_count:
                return

    def get_release(self, mbid: str) -> MBRelease:
        return self._parse(MBRelease, self._get(f"release/{mbid}", {"inc": "recordings+url-rels"}))
