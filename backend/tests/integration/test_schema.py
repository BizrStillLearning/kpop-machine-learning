"""Migration + constraints (PKs, FKs, uniques, checks, partial indexes) on real PostgreSQL."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import (
    ACTIVE_TABLES,
    ExternalPlatformMetric,
    MonthlyRanking,
    RankingRun,
    SalesObservation,
    Song,
)
from tests.helpers import make_album, make_artist, make_run, make_spotify_metric, make_video

pytestmark = pytest.mark.db


def test_migration_creates_exactly_the_nine_active_tables(engine: Engine) -> None:
    tables = set(inspect(engine).get_table_names()) - {"alembic_version"}
    assert tables == set(ACTIVE_TABLES)
    assert "model_versions" not in tables and "predictions" not in tables


def test_models_match_migration(engine: Engine) -> None:
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from app.db.models import Base

    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []


def _expect_integrity(session: Session, obj: object) -> None:
    session.add(obj)
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


def test_external_ids_are_unique(session: Session) -> None:
    make_artist(session, musicbrainz_id="00000000-0000-0000-0000-000000000001")
    session.commit()
    from app.db.models import Artist

    _expect_integrity(
        session, Artist(name="Other", musicbrainz_id="00000000-0000-0000-0000-000000000001")
    )


def test_album_requires_existing_artist(session: Session) -> None:
    import uuid

    from app.db.models import Album

    _expect_integrity(session, Album(artist_id=uuid.uuid4(), title="Orphan"))


def test_song_track_number_unique_per_album(session: Session) -> None:
    album = make_album(session, make_artist(session))
    session.add(Song(album_id=album.id, title="One", track_number=1))
    session.commit()
    _expect_integrity(session, Song(album_id=album.id, title="Dup", track_number=1))


def test_only_one_primary_video_per_album(session: Session) -> None:
    album = make_album(session, make_artist(session))
    make_video(session, album, "aaaaaaaaaaa", is_primary=True)
    session.commit()
    from app.db.models import AlbumVideo

    _expect_integrity(
        session,
        AlbumVideo(
            album_id=album.id,
            youtube_video_id="bbbbbbbbbbb",
            video_role="performance",
            is_primary=True,
        ),
    )


def test_video_role_and_id_format_are_checked(session: Session) -> None:
    album = make_album(session, make_artist(session))
    session.commit()
    from app.db.models import AlbumVideo

    _expect_integrity(
        session, AlbumVideo(album_id=album.id, youtube_video_id="ccccccccccc", video_role="fancam")
    )
    _expect_integrity(
        session, AlbumVideo(album_id=album.id, youtube_video_id="bad id", video_role="other")
    )


def test_spotify_popularity_range_and_daily_uniqueness(session: Session) -> None:
    album = make_album(session, make_artist(session))
    run = make_run(session)
    make_spotify_metric(session, album, run, snapshot=date(2026, 12, 1), popularity=50)
    session.commit()
    _expect_integrity(
        session,
        ExternalPlatformMetric(
            album_id=album.id,
            ingestion_run_id=run.id,
            platform="spotify",
            snapshot_date=date(2026, 12, 1),
            data_status="VALID",
            spotify_popularity=10,
            fetched_at=datetime.now(UTC),
        ),
    )
    _expect_integrity(
        session,
        ExternalPlatformMetric(
            album_id=album.id,
            ingestion_run_id=run.id,
            platform="spotify",
            snapshot_date=date(2026, 12, 2),
            data_status="VALID",
            spotify_popularity=101,
            fetched_at=datetime.now(UTC),
        ),
    )


def test_youtube_rows_require_video_and_30_day_expiry(session: Session) -> None:
    album = make_album(session, make_artist(session))
    video = make_video(session, album, "ddddddddddd")
    run = make_run(session, "youtube")
    session.commit()
    now = datetime.now(UTC)
    base = dict(
        album_id=album.id,
        ingestion_run_id=run.id,
        platform="youtube",
        snapshot_date=now.date(),
        data_status="VALID",
        youtube_view_count=1,
        fetched_at=now,
    )
    _expect_integrity(
        session, ExternalPlatformMetric(**base, album_video_id=video.id, expires_at=None)
    )
    _expect_integrity(
        session,
        ExternalPlatformMetric(
            **base, album_video_id=video.id, expires_at=now + timedelta(days=31)
        ),
    )
    _expect_integrity(
        session,
        ExternalPlatformMetric(**base, album_video_id=None, expires_at=now + timedelta(days=30)),
    )
    # spotify values on a youtube row are rejected
    _expect_integrity(
        session,
        ExternalPlatformMetric(
            **base,
            album_video_id=video.id,
            expires_at=now + timedelta(days=30),
            spotify_popularity=1,
        ),
    )


def test_youtube_metric_video_must_belong_to_same_album(session: Session) -> None:
    artist = make_artist(session)
    a1, a2 = make_album(session, artist, "A1"), make_album(session, artist, "A2")
    video = make_video(session, a1, "eeeeeeeeeee")
    run = make_run(session, "youtube")
    session.commit()
    now = datetime.now(UTC)
    _expect_integrity(
        session,
        ExternalPlatformMetric(
            album_id=a2.id,
            album_video_id=video.id,
            ingestion_run_id=run.id,
            platform="youtube",
            snapshot_date=now.date(),
            data_status="VALID",
            fetched_at=now,
            expires_at=now + timedelta(days=30),
        ),
    )


def test_ingestion_run_status_consistency(session: Session) -> None:
    from app.db.models import IngestionRun

    _expect_integrity(
        session, IngestionRun(source_name="spotify", status="succeeded", finished_at=None)
    )
    _expect_integrity(session, IngestionRun(source_name="hanteo_scraper", status="running"))


def test_monthly_ranking_enforces_complete_data_policy(session: Session) -> None:
    album = make_album(session, make_artist(session))
    run = RankingRun(
        period_month="2026-12",
        ranking_status="mtd",
        ranking_definition="engagement_based",
        weights_used={"spotify": 0.5, "youtube": 0.5},
        normalization_method="percentile_rank",
        missing_data_policy="complete_data_default",
        config_version="t",
        is_latest=True,
    )
    session.add(run)
    session.commit()
    common = dict(ranking_run_id=run.id, album_id=album.id, rank_position=1, effective_weights={})
    # COMPLETE without YouTube percentile is rejected
    _expect_integrity(
        session,
        MonthlyRanking(
            **common,
            composite_score=Decimal(50),
            score_type="COMPLETE",
            spotify_percentile=Decimal(50),
        ),
    )
    # PARTIAL with both sources is rejected
    _expect_integrity(
        session,
        MonthlyRanking(
            **common,
            composite_score=Decimal(50),
            score_type="PARTIAL_SCORE",
            spotify_percentile=Decimal(50),
            youtube_percentile=Decimal(50),
        ),
    )
    # PARTIAL with exactly one source is accepted
    session.add(
        MonthlyRanking(
            **common,
            composite_score=Decimal(50),
            score_type="PARTIAL_SCORE",
            spotify_percentile=Decimal(50),
        )
    )
    session.commit()


def test_one_latest_run_per_month_and_status(session: Session) -> None:
    def mk() -> RankingRun:
        return RankingRun(
            period_month="2026-11",
            ranking_status="finalized",
            ranking_definition="engagement_based",
            weights_used={"spotify": 0.5, "youtube": 0.5},
            normalization_method="percentile_rank",
            missing_data_policy="complete_data_default",
            config_version="t",
            is_latest=True,
        )

    session.add(mk())
    session.commit()
    _expect_integrity(session, mk())
    bad = mk()
    bad.is_latest, bad.period_month = False, "2026-13"
    _expect_integrity(session, bad)


def test_sales_observations_require_license_and_valid_period(session: Session) -> None:
    album = make_album(session, make_artist(session))
    session.commit()
    common = dict(
        album_id=album.id,
        chart_source="circle",
        granularity="weekly",
        sales_count=1,
        is_cumulative=False,
        data_origin="manual",
        observed_at=datetime.now(UTC),
    )
    _expect_integrity(
        session,
        SalesObservation(
            **common,
            period_start=date(2026, 1, 8),
            period_end=date(2026, 1, 1),
            license_reference="x",
        ),
    )
    _expect_integrity(
        session,
        SalesObservation(
            **common,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 7),
            license_reference=" ",
        ),
    )


def test_deleting_album_cascades_its_metrics(engine: Engine, session: Session) -> None:
    album = make_album(session, make_artist(session))
    run = make_run(session)
    make_spotify_metric(session, album, run, snapshot=date(2026, 12, 1), popularity=1)
    session.commit()
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM albums WHERE id = :id"), {"id": album.id})
        remaining = conn.execute(
            text("SELECT count(*) FROM external_platform_metrics")
        ).scalar_one()
    assert remaining == 0
