"""Pure normalization helpers (no I/O). Missing values stay None — never coerced to 0."""

from __future__ import annotations

import re
import unicodedata
import uuid
from datetime import date

_WS = re.compile(r"\s+")
_SPOTIFY_ID = re.compile(r"^[0-9A-Za-z]{22}$")
_SPOTIFY_URL = re.compile(
    r"^https?://open\.spotify\.com/(?:intl-[a-z-]+/)?(artist|album)/([0-9A-Za-z]{22})"
)
_YOUTUBE_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_FULL_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_BARCODE = re.compile(r"^\d{8,14}$")
_YOUTUBE_CHANNEL_URL = re.compile(
    r"^https?://(?:www\.|m\.)?youtube\.com/channel/(UC[A-Za-z0-9_-]{22})/?(?:[?#].*)?$"
)


def normalize_text(value: str | None) -> str | None:
    """NFC-normalize, collapse internal whitespace and trim. Blank -> None."""
    if value is None:
        return None
    cleaned = _WS.sub(" ", unicodedata.normalize("NFC", value)).strip()
    return cleaned or None


def normalize_mbid(value: str | None) -> str | None:
    """Return a canonical lowercase MBID, or None when the value is not a valid UUID."""
    if not value:
        return None
    try:
        return str(uuid.UUID(value.strip()))
    except ValueError:
        return None


def parse_full_date(value: str | None) -> date | None:
    """Parse `YYYY-MM-DD`. Partial dates (`YYYY`, `YYYY-MM`) return None (no invented day)."""
    if not value:
        return None
    match = _FULL_DATE.match(value.strip())
    if not match:
        return None
    try:
        return date(int(match[1]), int(match[2]), int(match[3]))
    except ValueError:
        return None


def normalize_release_type(primary_type: str | None) -> str | None:
    return primary_type.strip().lower() if primary_type and primary_type.strip() else None


def normalize_artist_type(mb_type: str | None) -> str | None:
    return mb_type.strip().lower() if mb_type and mb_type.strip() else None


def is_valid_spotify_id(value: str | None) -> bool:
    return bool(value and _SPOTIFY_ID.match(value))


def spotify_id_from_url(url: str, kind: str) -> str | None:
    """Extract a Spotify artist/album ID from an open.spotify.com URL of the given kind."""
    match = _SPOTIFY_URL.match(url.strip())
    if match and match[1] == kind:
        return match[2]
    return None


def is_valid_youtube_video_id(value: str | None) -> bool:
    return bool(value and _YOUTUBE_ID.match(value))


def normalize_barcode(value: str | None) -> str | None:
    """UPC/EAN digits only (8–14). Anything else (blank, "none", letters) -> None."""
    if not value:
        return None
    cleaned = value.strip()
    return cleaned if _BARCODE.match(cleaned) else None


def same_barcode(a: str | None, b: str | None) -> bool:
    """UPC-A (12) and EAN-13 with a leading 0 are the same code; compare without leading zeros."""
    if not a or not b:
        return False
    return a.lstrip("0") == b.lstrip("0")


def youtube_channel_id_from_url(url: str) -> str | None:
    """Only canonical `/channel/UC...` URLs; handles (`/@name`) or `/user/` need an API lookup."""
    match = _YOUTUBE_CHANNEL_URL.match(url.strip())
    return match.group(1) if match else None
