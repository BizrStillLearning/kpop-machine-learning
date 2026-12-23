"""Scheduler job logic (gating, locking, idempotency) and ranking persistence."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import MonthlyRanking, RankingRun
from app.jobs.runner import CATALOG_LOCK, JobStatus, _lock_key, read_watchlist, run_job
from app.services.ranking import calculate_and_store, load_spotify_signals
from tests.conftest import make_settings
from tests.helpers import make_album, make_artist, make_run, make_spotify_metric

pytestmark = pytest.mark.db
NOW = datetime(2026, 12, 9, 12, tzinfo=UTC)
DECIDED = dict(
    ranking_tie_method="average", ranking_min_cohort_size=1, ranking_spotify_signal="latest"
)


def test_job_not_enabled_is_skipped(factory: sessionmaker[Session]) -> None:
    out = run_job("musicbrainz_sync", make_settings(), factory)
    assert out.status == JobStatus.SKIPPED


@pytest.mark.parametrize("name", ["spotify_catalog_sync", "spotify_snapshot"])
def test_spotify_storage_jobs_are_blocked_even_when_enabled(
    factory: sessionmaker[Session], name: str
) -> None:
    out = run_job(name, make_settings(scheduler_enabled_jobs=name), factory)
    assert out.status == JobStatus.BLOCKED and "IV.3.1.1" in out.detail["reason"]


def test_unknown_job_fails(factory: sessionmaker[Session]) -> None:
    assert run_job("nope", make_settings(), factory).status == JobStatus.FAILED


@pytest.mark.parametrize("name", ["youtube_retention", "youtube_snapshot"])
def test_youtube_jobs_are_blocked_even_when_enabled(
    factory: sessionmaker[Session], name: str
) -> None:
    out = run_job(name, make_settings(scheduler_enabled_jobs=name), factory)
    assert out.status == JobStatus.BLOCKED


def test_youtube_snapshot_stays_blocked_after_approval(factory: sessionmaker[Session]) -> None:
    s = make_settings(scheduler_enabled_jobs="youtube_snapshot", youtube_compliance_approved=True)
    assert run_job("youtube_snapshot", s, factory).status == JobStatus.BLOCKED


def test_retention_job_runs_dry_when_approved(factory: sessionmaker[Session]) -> None:
    s = make_settings(scheduler_enabled_jobs="youtube_retention", youtube_compliance_approved=True)
    out = run_job("youtube_retention", s, factory, dry_run=True, now=NOW)
    assert out.status == JobStatus.SUCCEEDED and out.detail["dry_run"] is True


def test_monthly_ranking_job_blocked_until_pending_decisions_set(
    factory: sessionmaker[Session],
) -> None:
    out = run_job(
        "monthly_ranking", make_settings(scheduler_enabled_jobs="monthly_ranking"), factory
    )
    assert out.status == JobStatus.BLOCKED
    assert len(out.detail["details"]["pending"]) == 3


def test_overlapping_run_is_skipped(factory: sessionmaker[Session]) -> None:
    s = make_settings(
        scheduler_enabled_jobs="musicbrainz_sync", watchlist_path="does-not-exist.txt"
    )
    with factory() as holder:
        holder.execute(text("SELECT pg_advisory_lock(:k)"), {"k": _lock_key(CATALOG_LOCK)})
        out = run_job("musicbrainz_sync", s, factory)
        holder.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": _lock_key(CATALOG_LOCK)})
    assert out.status == JobStatus.SKIPPED and out.detail["reason"] == "already running"
    # lock released: runs now (empty watchlist => no-op success)
    assert run_job("musicbrainz_sync", s, factory).status == JobStatus.SUCCEEDED


def test_watchlist_parsing(tmp_path) -> None:  # type: ignore[no-untyped-def]
    f = tmp_path / "w.txt"
    f.write_text("# comment\n\n abc \nxyz\n", encoding="utf-8")
    assert read_watchlist(str(f)) == ["abc", "xyz"]


def _seed(session: Session) -> None:
    artist = make_artist(session)
    run = make_run(session)
    for i, pops in enumerate([(10, 30), (50, None), (90, 70)]):
        album = make_album(session, artist, f"Album {i}")
        make_spotify_metric(session, album, run, snapshot=date(2026, 12, 1), popularity=pops[0])
        make_spotify_metric(session, album, run, snapshot=date(2026, 12, 5), popularity=pops[1])
    session.commit()


def test_spotify_signal_methods(session: Session) -> None:
    _seed(session)
    latest = sorted(load_spotify_signals(session, "2026-12", "latest").values())
    average = sorted(load_spotify_signals(session, "2026-12", "period_average").values())
    # "latest" skips the UNAVAILABLE (NULL) snapshot instead of treating it as 0
    assert [int(v) for v in latest] == [30, 50, 70]
    assert [float(v) for v in average] == [20.0, 50.0, 80.0]


def test_ranking_with_youtube_disabled_is_partial_only_and_rerun_supersedes(
    factory: sessionmaker[Session], session: Session
) -> None:
    _seed(session)
    settings = make_settings(**DECIDED)
    with factory() as s, s.begin():
        run1, result = calculate_and_store(s, settings, "2026-12", NOW)
    assert result.main == [] and len(result.partial) == 3
    assert run1.ranking_status == "mtd"
    with factory() as s, s.begin():
        calculate_and_store(s, settings, "2026-12", NOW)
    runs = session.execute(select(RankingRun)).scalars().all()
    assert len(runs) == 2 and sum(r.is_latest for r in runs) == 1
    types = set(session.execute(select(MonthlyRanking.score_type)).scalars())
    assert types == {"PARTIAL_SCORE"}
    assert (
        session.execute(
            select(func.count())
            .select_from(MonthlyRanking)
            .where(MonthlyRanking.youtube_percentile.is_not(None))
        ).scalar_one()
        == 0
    )


def test_monthly_ranking_job_succeeds_when_decided(
    factory: sessionmaker[Session], session: Session
) -> None:
    _seed(session)
    s = make_settings(scheduler_enabled_jobs="monthly_ranking", **DECIDED)
    out = run_job("monthly_ranking", s, factory, now=NOW)
    assert out.status == JobStatus.SUCCEEDED
    assert (out.detail["main"], out.detail["partial"]) == (0, 3)


def test_past_month_is_finalized(factory: sessionmaker[Session], session: Session) -> None:
    _seed(session)
    with factory() as s, s.begin():
        run, _ = calculate_and_store(s, make_settings(**DECIDED), "2026-11", NOW)
    assert run.ranking_status == "finalized"
