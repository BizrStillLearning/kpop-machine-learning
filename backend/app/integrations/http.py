"""Shared HTTP request helper with timeout handling and exponential backoff retries."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.errors import ExternalAPIError, ExternalNotFoundError

logger = logging.getLogger(__name__)

RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})
MAX_RETRY_AFTER_SECONDS = 120.0


@dataclass
class RetryPolicy:
    max_retries: int = 3
    backoff_base: float = 1.0
    backoff_max: float = 30.0
    retry_status: frozenset[int] = field(default_factory=lambda: RETRYABLE_STATUS)

    def delay(self, attempt: int, retry_after: float | None) -> float:
        if retry_after is not None:
            return min(retry_after, MAX_RETRY_AFTER_SECONDS)
        return min(self.backoff_base * (2**attempt), self.backoff_max)


def parse_retry_after(response: httpx.Response) -> float | None:
    value = response.headers.get("Retry-After")
    if value is None:
        return None
    try:
        return max(float(value), 0.0)
    except ValueError:
        return None  # HTTP-date form is not used by these APIs; fall back to backoff


def send_with_retry(
    client: httpx.Client,
    request_factory: Callable[[], httpx.Request],
    *,
    source: str,
    policy: RetryPolicy,
    sleep: Callable[[float], None] = time.sleep,
    before_attempt: Callable[[], None] | None = None,
    on_retryable: Callable[[httpx.Response | None, float], None] | None = None,
) -> httpx.Response:
    """Send a request, retrying on transient failures. Returns a 2xx response or raises.

    - 404 raises :class:`ExternalNotFoundError` (never retried).
    - 429/5xx and network/timeout errors are retried with exponential backoff, honouring
      ``Retry-After`` when present.
    - Other 4xx raise :class:`ExternalAPIError` immediately.
    """
    attempt = 0
    while True:
        if before_attempt is not None:
            before_attempt()
        request = request_factory()
        try:
            response = client.send(request)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            if attempt >= policy.max_retries:
                raise ExternalAPIError(
                    f"{source}: network error after {attempt + 1} attempt(s): {type(exc).__name__}",
                    source=source,
                ) from exc
            delay = policy.delay(attempt, None)
            logger.warning(
                "external request failed, retrying",
                extra={"source": source, "error": type(exc).__name__, "delay_s": delay},
            )
            if on_retryable is not None:
                on_retryable(None, delay)
            sleep(delay)
            attempt += 1
            continue

        if response.is_success:
            return response
        if response.status_code == 404:
            raise ExternalNotFoundError(
                f"{source}: resource not found",
                source=source,
                http_status=404,
                details=_safe_error_body(response),
            )
        if response.status_code in policy.retry_status and attempt < policy.max_retries:
            delay = policy.delay(attempt, parse_retry_after(response))
            logger.warning(
                "external request returned retryable status",
                extra={"source": source, "status": response.status_code, "delay_s": delay},
            )
            if on_retryable is not None:
                on_retryable(response, delay)
            sleep(delay)
            attempt += 1
            continue
        raise ExternalAPIError(
            f"{source}: HTTP {response.status_code}",
            source=source,
            http_status=response.status_code,
            details=_safe_error_body(response),
        )


def _safe_error_body(response: httpx.Response) -> Any:
    try:
        body = response.json()
    except ValueError:
        return response.text[:500] or None
    return body.get("error", body) if isinstance(body, dict) else body
