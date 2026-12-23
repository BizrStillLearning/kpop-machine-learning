"""Application configuration loaded from environment variables (and an optional `.env`)."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# `.env` is looked up in the repository root and in backend/ (first match wins per variable).
_BACKEND_DIR = Path(__file__).resolve().parents[2]
_ENV_FILES = (_BACKEND_DIR.parent / ".env", _BACKEND_DIR / ".env")

#: MusicBrainz enforces an average of at most one request per second per client.
MUSICBRAINZ_MIN_ALLOWED_INTERVAL = 1.0

_USER_AGENT_RE = re.compile(r"^\S+/\S+ \(.+\)$")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        env_ignore_empty=True,  # `KEY=` in .env means "unset" (use the default)
    )

    app_env: Literal["local", "test", "production"] = "local"
    log_level: str = "INFO"
    log_format: Literal["text", "json"] = "text"
    allowed_origins: str = "http://localhost:3001"

    database_url: str = "postgresql+psycopg://kpop:kpop_local_password@localhost:5433/kpop"

    musicbrainz_base_url: str = "https://musicbrainz.org/ws/2"
    musicbrainz_user_agent: str = ""
    musicbrainz_min_interval_seconds: float = MUSICBRAINZ_MIN_ALLOWED_INTERVAL
    musicbrainz_release_types: str = "album,ep"

    spotify_accounts_url: str = "https://accounts.spotify.com/api/token"
    spotify_api_base_url: str = "https://api.spotify.com/v1"
    spotify_client_id: str = ""
    spotify_client_secret: SecretStr = SecretStr("")

    # Apple Music API (charts only). Developer token = ES256 JWT signed with a MusicKit private
    # key (.p8). The key file stays outside the repository; only its path is configured here.
    apple_music_api_base_url: str = "https://api.music.apple.com/v1"
    apple_music_team_id: str = ""
    apple_music_key_id: str = ""
    apple_music_private_key_path: str = ""
    apple_music_storefronts: str = "kr,id"
    apple_music_chart_limit: int = Field(default=200, ge=1, le=200)  # Apple max per page: 200
    apple_music_max_pages: int = Field(default=5, ge=1, le=50)

    youtube_api_base_url: str = "https://www.googleapis.com/youtube/v3"
    youtube_api_key: SecretStr = SecretStr("")
    youtube_compliance_approved: bool = False
    # Local guard below Google's default 10,000 units/day; counted per process (see youtube.py).
    youtube_daily_quota_units: int = Field(default=2000, ge=0)
    youtube_cache_ttl_seconds: int = Field(default=3600, ge=60, le=86400)
    # Bearer token for POST /api/v1/sync/jobs/{name}. Empty = the sync endpoint is disabled.
    sync_api_token: SecretStr = SecretStr("")

    http_timeout_seconds: float = Field(default=15.0, gt=0)
    http_max_retries: int = Field(default=3, ge=0, le=10)

    scheduler_enabled_jobs: str = ""
    watchlist_path: str = str(_BACKEND_DIR.parent / "config" / "watchlist.txt")

    # Public API protection (RECOMMENDED 60–120 req/min per IP). 0 disables the limiter.
    rate_limit_per_minute: int = Field(default=120, ge=0)

    # Ranking methodology details that are PENDING owner decisions. No defaults on purpose:
    # the ranking job refuses to run until all three are set explicitly.
    ranking_tie_method: Literal["", "average", "min", "max"] = ""
    ranking_min_cohort_size: int | None = Field(default=None, ge=1)
    ranking_spotify_signal: Literal["", "latest", "period_average"] = ""

    # Stage 4 ML integration. Each value is one Phase 3 run directory (model.joblib +
    # metadata.json). Empty = no model is served for that horizon (status UNAVAILABLE).
    # Setting a path is the operator's explicit activation step; artifacts are only loaded if
    # they also pass the checks in kpop_ml.inference.load_artifact.
    ml_model_7d_path: str = ""
    ml_model_30d_path: str = ""

    @field_validator("musicbrainz_min_interval_seconds")
    @classmethod
    def _respect_musicbrainz_rate_limit(cls, value: float) -> float:
        if value < MUSICBRAINZ_MIN_ALLOWED_INTERVAL:
            raise ValueError(
                "MUSICBRAINZ_MIN_INTERVAL_SECONDS must be >= 1.0 (MusicBrainz allows 1 req/s)"
            )
        return value

    @field_validator("musicbrainz_user_agent")
    @classmethod
    def _validate_user_agent(cls, value: str) -> str:
        value = value.strip()
        if value and not _USER_AGENT_RE.match(value):
            raise ValueError(
                "MUSICBRAINZ_USER_AGENT must look like 'AppName/1.0 ( contact@example.com )'"
            )
        return value

    @property
    def cors_origins(self) -> list[str]:
        return _split_csv(self.allowed_origins)

    @property
    def enabled_jobs(self) -> set[str]:
        return set(_split_csv(self.scheduler_enabled_jobs))

    @property
    def release_types(self) -> list[str]:
        return [t.lower() for t in _split_csv(self.musicbrainz_release_types)]

    @property
    def ml_model_paths(self) -> dict[str, str]:
        return {"7d": self.ml_model_7d_path.strip(), "30d": self.ml_model_30d_path.strip()}

    @property
    def apple_music_configured(self) -> bool:
        return bool(
            self.apple_music_team_id
            and self.apple_music_key_id
            and self.apple_music_private_key_path
        )

    @property
    def apple_music_storefront_list(self) -> list[str]:
        return [s.lower() for s in _split_csv(self.apple_music_storefronts)]

    @property
    def spotify_configured(self) -> bool:
        return bool(self.spotify_client_id and self.spotify_client_secret.get_secret_value())


def _split_csv(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
