"""Apple Music API adapter: developer token (ES256 JWT) + catalog album charts.

Only `GET /v1/catalog/{storefront}/charts?types=albums` is used. No Music-User-Token is needed
for catalog data. The private key is read from APPLE_MUSIC_PRIVATE_KEY_PATH and never logged.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import jwt
from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import ConfigurationError, ExternalAPIError
from app.integrations.http import RetryPolicy, send_with_retry
from app.schemas.external.apple_music import AMAlbum, AMChartResponse

SOURCE = "apple_music"
TOKEN_LIFETIME_SECONDS = 12 * 3600  # Apple allows up to 15777000 s (6 months); keep it short
TOKEN_RENEW_MARGIN_SECONDS = 300
DEFAULT_CHART = "most-played"


class AppleMusicTokenProvider:
    """Signs and caches the developer token (header alg=ES256 + kid; claims iss, iat, exp)."""

    def __init__(self, settings: Settings, *, clock: Callable[[], float] = time.time) -> None:
        if not settings.apple_music_configured:
            raise ConfigurationError(
                "APPLE_MUSIC_TEAM_ID, APPLE_MUSIC_KEY_ID and APPLE_MUSIC_PRIVATE_KEY_PATH "
                "are required"
            )
        self._settings = settings
        self._clock = clock
        self._lock = threading.Lock()
        self._token: str | None = None
        self._expires_at = 0.0

    def _private_key(self) -> str:
        path = Path(self._settings.apple_music_private_key_path)
        try:
            return path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ConfigurationError("APPLE_MUSIC_PRIVATE_KEY_PATH cannot be read") from exc

    def get(self) -> str:
        with self._lock:
            now = self._clock()
            if self._token is None or now >= self._expires_at - TOKEN_RENEW_MARGIN_SECONDS:
                iat = int(now)
                exp = iat + TOKEN_LIFETIME_SECONDS
                try:
                    self._token = jwt.encode(
                        {"iss": self._settings.apple_music_team_id, "iat": iat, "exp": exp},
                        self._private_key(),
                        algorithm="ES256",
                        headers={"kid": self._settings.apple_music_key_id},
                    )
                except (ValueError, TypeError, jwt.PyJWTError) as exc:
                    raise ConfigurationError(
                        "Apple Music private key is not a valid ES256 (.p8) key"
                    ) from exc
                self._expires_at = float(exp)
            return self._token

    def invalidate(self) -> None:
        with self._lock:
            self._token = None


@dataclass(frozen=True)
class ChartAlbum:
    position: int  # 1-based position in the chart as returned (popularity order)
    chart: str
    chart_name: str
    album: AMAlbum


class AppleMusicClient:
    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.Client | None = None,
        tokens: AppleMusicTokenProvider | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._base = settings.apple_music_api_base_url.rstrip("/")
        self._origin = self._base.removesuffix("/v1")
        self._client = http_client or httpx.Client(timeout=settings.http_timeout_seconds)
        self._tokens = tokens or AppleMusicTokenProvider(settings)
        self._policy = RetryPolicy(max_retries=settings.http_max_retries)
        self._sleep = sleep

    def close(self) -> None:
        self._client.close()

    def _get(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        for attempt in range(2):  # second attempt only after a 401 (token rejected)
            token = self._tokens.get()
            try:
                response = send_with_retry(
                    self._client,
                    lambda t=token: self._client.build_request(  # type: ignore[misc]
                        "GET", url, params=params, headers={"Authorization": f"Bearer {t}"}
                    ),
                    source=SOURCE,
                    policy=self._policy,
                    sleep=self._sleep,
                )
            except ExternalAPIError as exc:
                if exc.http_status == 401 and attempt == 0:
                    self._tokens.invalidate()
                    continue
                codes = _apple_error_codes(exc.details)
                if codes:  # str(exc) is what ingestion stores in error_summary
                    raise type(exc)(
                        f"{exc.message} (Apple error code {', '.join(codes)})",
                        source=exc.source,
                        http_status=exc.http_status,
                        details=exc.details,
                    ) from exc
                raise
            try:
                data = response.json()
            except ValueError as exc:
                raise ExternalAPIError("apple_music: invalid JSON", source=SOURCE) from exc
            if not isinstance(data, dict):
                raise ExternalAPIError("apple_music: unexpected payload", source=SOURCE)
            return data
        raise ExternalAPIError("apple_music: unauthorized", source=SOURCE, http_status=401)

    def album_chart(
        self, storefront: str, *, chart: str = DEFAULT_CHART, limit: int = 200, max_pages: int = 5
    ) -> list[ChartAlbum]:
        """All pages of one album chart, following `next` (a relative path) up to max_pages.

        Raises instead of returning a partial chart: a truncated chart must never be stored as
        the complete snapshot of the day.
        """
        url = f"{self._base}/catalog/{storefront}/charts"
        params: dict[str, Any] | None = {"types": "albums", "chart": chart, "limit": limit}
        out: list[ChartAlbum] = []
        for page_no in range(max_pages):
            payload = self._get(url, params)
            try:
                charts = AMChartResponse.model_validate(payload).results.albums
            except ValidationError as exc:
                raise ExternalAPIError(
                    "apple_music: chart payload failed validation",
                    source=SOURCE,
                    details=exc.errors(include_url=False)[:5],
                ) from exc
            page = next((c for c in charts if c.chart == chart), None)
            if page is None:
                if page_no == 0:
                    break  # no chart at all: ingestion treats the empty result as a failure
                raise ExternalAPIError(
                    f"apple_music: page {page_no + 1} of chart {chart!r} is missing; "
                    "chart incomplete",
                    source=SOURCE,
                )
            for album in page.data:
                out.append(ChartAlbum(len(out) + 1, page.chart, page.name, album))
            if not page.next:
                return out
            if not page.next.startswith("/v1/"):
                raise ExternalAPIError("apple_music: unexpected next link", source=SOURCE)
            url, params = f"{self._origin}{page.next}", None
        else:
            raise ExternalAPIError(
                f"apple_music: chart {chart!r} has more than {max_pages} page(s) "
                "(APPLE_MUSIC_MAX_PAGES); chart incomplete",
                source=SOURCE,
            )
        return out


def _apple_error_codes(details: Any) -> list[str]:
    """Apple's `errors[].code` values from an error body; nothing else from the body is kept."""
    errors = details.get("errors") if isinstance(details, dict) else None
    if not isinstance(errors, list):
        return []
    codes = (str(e.get("code", "")) for e in errors[:3] if isinstance(e, dict))
    return [c for c in codes if c.isalnum() and len(c) <= 20]
