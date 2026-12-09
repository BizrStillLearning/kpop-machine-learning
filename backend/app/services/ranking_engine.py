"""Engagement-Based Digital Popularity ranking — pure computation (no I/O).

CONFIRMED and enforced here:
- weights 50% Spotify / 50% YouTube for COMPLETE scores;
- Percentile Rank normalization, higher value => higher percentile, range 0–100,
  `percentile = rank / N * 100` (RECOMMENDED formula, PRD §2.4);
- Complete Data Default: COMPLETE requires both sources; albums with exactly one source go to a
  separate PARTIAL_SCORE group with 100% weight on the available source; missing values are
  never replaced by 0; albums with no source are excluded.

PENDING (must be supplied explicitly by the project owner — there are no defaults):
- tie handling (`tie_method`), minimum cohort size (`min_cohort_size`),
  final Spotify signal (`spotify_signal`, used by the data loader).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal
from uuid import UUID

TieMethod = Literal["average", "min", "max"]
WEIGHTS = {"spotify": Decimal("0.5"), "youtube": Decimal("0.5")}
_Q = Decimal("0.0001")


@dataclass(frozen=True)
class AlbumSignals:
    album_id: UUID
    spotify: Decimal | None  # Spotify popularity signal (indicator, not streams)
    youtube: Decimal | None  # YouTube delta views within the period (never cumulative)


@dataclass(frozen=True)
class RankedAlbum:
    album_id: UUID
    score_type: Literal["COMPLETE", "PARTIAL_SCORE"]
    composite_score: Decimal
    rank_position: int
    spotify_percentile: Decimal | None
    youtube_percentile: Decimal | None
    effective_weights: dict[str, float]


@dataclass(frozen=True)
class RankingComputation:
    main: list[RankedAlbum]
    partial: list[RankedAlbum]
    total_albums_evaluated: int
    suppressed_groups: dict[str, int]  # group -> size, when below min_cohort_size


def percentile_ranks(values: Mapping[UUID, Decimal], tie_method: TieMethod) -> dict[UUID, Decimal]:
    """Percentile rank (0–100] of each value within the cohort; higher value => higher score."""
    n = len(values)
    if n == 0:
        return {}
    ordered = sorted(values.items(), key=lambda kv: kv[1])
    result: dict[UUID, Decimal] = {}
    i = 0
    while i < n:
        j = i
        while j + 1 < n and ordered[j + 1][1] == ordered[i][1]:
            j += 1
        lo, hi = i + 1, j + 1  # 1-based ranks occupied by this tie group
        if tie_method == "average":
            rank = Decimal(lo + hi) / 2
        elif tie_method == "min":
            rank = Decimal(lo)
        elif tie_method == "max":
            rank = Decimal(hi)
        else:  # pragma: no cover - guarded by typing/config validation
            raise ValueError(f"unknown tie method {tie_method!r}")
        pct = (rank / n * 100).quantize(_Q, rounding=ROUND_HALF_UP)
        for k in range(i, j + 1):
            result[ordered[k][0]] = pct
        i = j + 1
    return result


def _assign_positions(items: list[RankedAlbum]) -> list[RankedAlbum]:
    """Standard competition ranking on composite score (equal scores share a position)."""
    ordered = sorted(items, key=lambda r: (-r.composite_score, str(r.album_id)))
    out: list[RankedAlbum] = []
    for idx, item in enumerate(ordered):
        if idx > 0 and item.composite_score == ordered[idx - 1].composite_score:
            position = out[-1].rank_position
        else:
            position = idx + 1
        out.append(
            RankedAlbum(
                item.album_id,
                item.score_type,
                item.composite_score,
                position,
                item.spotify_percentile,
                item.youtube_percentile,
                item.effective_weights,
            )
        )
    return out


def compute_ranking(
    signals: list[AlbumSignals], *, tie_method: TieMethod, min_cohort_size: int
) -> RankingComputation:
    if min_cohort_size < 1:
        raise ValueError("min_cohort_size must be >= 1")
    spotify_pct = percentile_ranks(
        {s.album_id: s.spotify for s in signals if s.spotify is not None}, tie_method
    )
    youtube_pct = percentile_ranks(
        {s.album_id: s.youtube for s in signals if s.youtube is not None}, tie_method
    )

    complete: list[RankedAlbum] = []
    partial: list[RankedAlbum] = []
    for s in signals:
        sp, yt = spotify_pct.get(s.album_id), youtube_pct.get(s.album_id)
        if sp is not None and yt is not None:
            score = (WEIGHTS["spotify"] * sp + WEIGHTS["youtube"] * yt).quantize(_Q)
            complete.append(
                RankedAlbum(
                    s.album_id, "COMPLETE", score, 0, sp, yt, {"spotify": 0.5, "youtube": 0.5}
                )
            )
        elif sp is not None:
            partial.append(
                RankedAlbum(
                    s.album_id, "PARTIAL_SCORE", sp, 0, sp, None, {"spotify": 1.0, "youtube": 0.0}
                )
            )
        elif yt is not None:
            partial.append(
                RankedAlbum(
                    s.album_id, "PARTIAL_SCORE", yt, 0, None, yt, {"spotify": 0.0, "youtube": 1.0}
                )
            )
        # neither source: excluded (no score is invented)

    suppressed: dict[str, int] = {}
    if 0 < len(complete) < min_cohort_size:
        suppressed["COMPLETE"] = len(complete)
        complete = []
    if 0 < len(partial) < min_cohort_size:
        suppressed["PARTIAL_SCORE"] = len(partial)
        partial = []
    evaluated = sum(1 for s in signals if s.spotify is not None or s.youtube is not None)
    return RankingComputation(
        main=_assign_positions(complete),
        partial=_assign_positions(partial),
        total_albums_evaluated=evaluated,
        suppressed_groups=suppressed,
    )
