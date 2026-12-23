"""Config validation, normalization, rate limiting and HTTP retry behaviour."""

from __future__ import annotations

from datetime import date

import httpx
import pytest
from pydantic import ValidationError

from app.core.errors import ExternalAPIError, ExternalNotFoundError
from app.core.rate_limit import MinIntervalRateLimiter
from app.ingestion import normalize as nz
from app.integrations.http import RetryPolicy, send_with_retry
from tests.conftest import make_settings
from tests.helpers import Recorder


# -- config ------------------------------------------------------------------------------------
def test_musicbrainz_interval_cannot_be_below_one_second() -> None:
    with pytest.raises(ValidationError):
        make_settings(musicbrainz_min_interval_seconds=0.5)


def test_musicbrainz_user_agent_format_is_validated() -> None:
    with pytest.raises(ValidationError):
        make_settings(musicbrainz_user_agent="python-requests")
    assert make_settings(musicbrainz_user_agent="App/1.0 ( a@b.c )").musicbrainz_user_agent


def test_youtube_is_disabled_by_default() -> None:
    assert make_settings().youtube_compliance_approved is False


def test_csv_settings_are_parsed() -> None:
    s = make_settings(scheduler_enabled_jobs=" a, b ,,", allowed_origins="http://x, http://y")
    assert s.enabled_jobs == {"a", "b"}
    assert s.cors_origins == ["http://x", "http://y"]


# -- normalization -----------------------------------------------------------------------------
def test_normalize_text_collapses_whitespace_and_nfc() -> None:
    assert nz.normalize_text("  Hello \t  World ") == "Hello World"
    assert nz.normalize_text("Café") == "Café"
    assert nz.normalize_text("   ") is None
    assert nz.normalize_text(None) is None


def test_normalize_mbid() -> None:
    raw = "5B11F4CE-A62D-471E-81FC-A69A8278C7DA"
    assert nz.normalize_mbid(raw) == raw.lower()
    assert nz.normalize_mbid("not-a-uuid") is None
    assert nz.normalize_mbid(None) is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2022-07-05", date(2022, 7, 5)),
        ("2022-07", None),  # partial date: a day is never invented
        ("2022", None),
        ("2022-02-30", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_full_date(raw: str | None, expected: date | None) -> None:
    assert nz.parse_full_date(raw) == expected


def test_spotify_id_from_url() -> None:
    sid = "4aawyAB9vmqN3uQ7FjRGTy"
    assert nz.spotify_id_from_url(f"https://open.spotify.com/album/{sid}", "album") == sid
    assert nz.spotify_id_from_url(f"https://open.spotify.com/intl-ko/album/{sid}", "album") == sid
    assert nz.spotify_id_from_url(f"https://open.spotify.com/artist/{sid}", "album") is None
    assert nz.spotify_id_from_url("https://example.com/album/x", "album") is None


def test_youtube_id_validation() -> None:
    assert nz.is_valid_youtube_video_id("dQw4w9WgXcQ")
    assert not nz.is_valid_youtube_video_id("short")
    assert not nz.is_valid_youtube_video_id("has space!!")


# -- rate limiter ------------------------------------------------------------------------------
class FakeClock:
    def __init__(self) -> None:
        self.t = 100.0
        self.sleeps: list[float] = []

    def now(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.t += seconds


def test_rate_limiter_enforces_min_interval() -> None:
    clock = FakeClock()
    limiter = MinIntervalRateLimiter(1.0, clock=clock.now, sleep=clock.sleep)
    for _ in range(3):
        limiter.acquire()
    assert clock.sleeps == [1.0, 1.0]


def test_rate_limiter_does_not_sleep_when_interval_elapsed() -> None:
    clock = FakeClock()
    limiter = MinIntervalRateLimiter(1.0, clock=clock.now, sleep=clock.sleep)
    limiter.acquire()
    clock.t += 5
    limiter.acquire()
    assert clock.sleeps == []


def test_rate_limiter_penalize_pushes_next_call() -> None:
    clock = FakeClock()
    limiter = MinIntervalRateLimiter(1.0, clock=clock.now, sleep=clock.sleep)
    limiter.acquire()
    limiter.penalize(10)
    limiter.acquire()
    assert clock.sleeps == [10.0]


# -- HTTP retry --------------------------------------------------------------------------------
def _send(rec: Recorder, sleeps: list[float], retries: int = 2) -> httpx.Response:
    client = rec.client()
    return send_with_retry(
        client,
        lambda: client.build_request("GET", "https://api.test/x"),
        source="test",
        policy=RetryPolicy(max_retries=retries, backoff_base=1.0),
        sleep=sleeps.append,
    )


def test_retry_honours_retry_after_then_succeeds() -> None:
    responses = iter(
        [httpx.Response(429, headers={"Retry-After": "3"}), httpx.Response(200, json={})]
    )
    rec = Recorder(lambda _: next(responses))
    sleeps: list[float] = []
    assert _send(rec, sleeps).status_code == 200
    assert sleeps == [3.0]


def test_retry_exponential_backoff_on_503_then_gives_up() -> None:
    rec = Recorder(lambda _: httpx.Response(503))
    sleeps: list[float] = []
    with pytest.raises(ExternalAPIError) as exc:
        _send(rec, sleeps, retries=2)
    assert exc.value.http_status == 503
    assert sleeps == [1.0, 2.0]
    assert len(rec.requests) == 3


def test_404_is_not_retried() -> None:
    rec = Recorder(lambda _: httpx.Response(404))
    with pytest.raises(ExternalNotFoundError):
        _send(rec, [])
    assert len(rec.requests) == 1


def test_timeout_is_retried_then_raises() -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    rec = Recorder(boom)
    sleeps: list[float] = []
    with pytest.raises(ExternalAPIError, match="network error"):
        _send(rec, sleeps, retries=1)
    assert len(rec.requests) == 2


def test_client_error_is_not_retried() -> None:
    rec = Recorder(lambda _: httpx.Response(400, json={"error": "bad"}))
    with pytest.raises(ExternalAPIError) as exc:
        _send(rec, [])
    assert exc.value.http_status == 400
    assert len(rec.requests) == 1


def test_env_template_parses_with_empty_values(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """Copying .env.example to .env must not crash on blank optional values."""
    from app.core.config import Settings

    env = tmp_path / ".env"
    env.write_text(
        "RANKING_MIN_COHORT_SIZE=\nRANKING_TIE_METHOD=\nSPOTIFY_CLIENT_ID=\n", encoding="utf-8"
    )
    s = Settings(_env_file=env)  # type: ignore[call-arg]
    assert s.ranking_min_cohort_size is None and s.ranking_tie_method == ""


# -- Spotify credential status (B5) --------------------------------------------------------------
def test_spotify_credential_status_needs_a_real_authentication_for_configured() -> None:
    from datetime import UTC, datetime

    from app.services.integration_status import spotify_credential_status

    ok = make_settings(spotify_client_id="a" * 32, spotify_client_secret="b" * 32)
    assert spotify_credential_status(make_settings(spotify_client_id=""), None) == "MISSING"
    same = make_settings(spotify_client_id="a" * 32, spotify_client_secret="a" * 32)
    assert spotify_credential_status(same, datetime.now(UTC)) == "INVALID"
    assert spotify_credential_status(ok, None) == "UNVERIFIED"  # set, never authenticated
    assert spotify_credential_status(ok, datetime.now(UTC)) == "CONFIGURED"


def test_spotify_storage_cli_commands_are_blocked(capsys) -> None:  # type: ignore[no-untyped-def]
    from app.cli import main

    for command in (["ingest", "spotify-catalog"], ["ingest", "spotify-snapshot"]):
        assert main(command) == 5  # EXIT_CODES[BLOCKED]
        assert "IV.3.1.1" in capsys.readouterr().out
