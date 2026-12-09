"""Pure ranking engine: Percentile Rank, 50/50 weights, Complete Data Default."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from app.services.ranking_engine import AlbumSignals, compute_ranking, percentile_ranks


def u(n: int) -> uuid.UUID:
    return uuid.UUID(int=n)


def test_percentile_higher_value_gets_higher_score() -> None:
    pct = percentile_ranks(
        {u(1): Decimal(10), u(2): Decimal(20), u(3): Decimal(30), u(4): Decimal(40)}, "average"
    )
    assert pct == {
        u(1): Decimal("25.0000"),
        u(2): Decimal("50.0000"),
        u(3): Decimal("75.0000"),
        u(4): Decimal("100.0000"),
    }


@pytest.mark.parametrize(
    ("method", "tied"),
    [("average", Decimal("62.5000")), ("min", Decimal("50.0000")), ("max", Decimal("75.0000"))],
)
def test_tie_methods(method: str, tied: Decimal) -> None:
    pct = percentile_ranks(
        {u(1): Decimal(1), u(2): Decimal(5), u(3): Decimal(5), u(4): Decimal(9)}, method
    )  # type: ignore[arg-type]
    assert pct[u(2)] == pct[u(3)] == tied


def test_complete_and_partial_are_separated_and_missing_is_never_zero() -> None:
    signals = [
        AlbumSignals(u(1), Decimal(80), Decimal(1000)),
        AlbumSignals(u(2), Decimal(60), Decimal(3000)),
        AlbumSignals(u(3), Decimal(90), None),  # spotify only
        AlbumSignals(u(4), None, Decimal(500)),  # youtube only
        AlbumSignals(u(5), None, None),  # no data -> excluded
    ]
    result = compute_ranking(signals, tie_method="average", min_cohort_size=1)
    assert {r.album_id for r in result.main} == {u(1), u(2)}
    assert {r.album_id for r in result.partial} == {u(3), u(4)}
    assert result.total_albums_evaluated == 4
    for r in result.main:
        assert r.score_type == "COMPLETE"
        assert r.effective_weights == {"spotify": 0.5, "youtube": 0.5}
        assert r.composite_score == (r.spotify_percentile / 2 + r.youtube_percentile / 2).quantize(
            Decimal("0.0001")
        )  # type: ignore[operator]
    sp_only = next(r for r in result.partial if r.album_id == u(3))
    assert sp_only.youtube_percentile is None
    assert sp_only.effective_weights == {"spotify": 1.0, "youtube": 0.0}
    assert sp_only.composite_score == sp_only.spotify_percentile


def test_rank_positions_are_per_group_and_descending() -> None:
    signals = [AlbumSignals(u(i), Decimal(i), Decimal(i)) for i in range(1, 5)]
    result = compute_ranking(signals, tie_method="average", min_cohort_size=1)
    assert [r.album_id for r in result.main] == [u(4), u(3), u(2), u(1)]
    assert [r.rank_position for r in result.main] == [1, 2, 3, 4]


def test_equal_scores_share_position() -> None:
    signals = [
        AlbumSignals(u(1), Decimal(5), None),
        AlbumSignals(u(2), Decimal(5), None),
        AlbumSignals(u(3), Decimal(1), None),
    ]
    result = compute_ranking(signals, tie_method="average", min_cohort_size=1)
    assert [r.rank_position for r in result.partial] == [1, 1, 3]


def test_groups_below_min_cohort_are_suppressed() -> None:
    signals = [AlbumSignals(u(1), Decimal(5), None), AlbumSignals(u(2), Decimal(6), None)]
    result = compute_ranking(signals, tie_method="average", min_cohort_size=10)
    assert result.partial == [] and result.main == []
    assert result.suppressed_groups == {"PARTIAL_SCORE": 2}


def test_spotify_only_world_produces_no_main_ranking() -> None:
    """With YouTube disabled no album can be COMPLETE: no fake 50:50 ranking is produced."""
    signals = [AlbumSignals(u(i), Decimal(i * 10), None) for i in range(1, 6)]
    result = compute_ranking(signals, tie_method="average", min_cohort_size=1)
    assert result.main == []
    assert len(result.partial) == 5


def test_invalid_min_cohort() -> None:
    with pytest.raises(ValueError):
        compute_ranking([], tie_method="average", min_cohort_size=0)
