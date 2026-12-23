"""Operator CLI: `kpop <command>` (or `python -m app.cli <command>`)."""

from __future__ import annotations

import argparse
import json
import logging
import sys
import uuid
from collections.abc import Callable
from typing import Any

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import configure_logging
from app.db.session import check_database, get_engine, make_session_factory, session_scope

logger = logging.getLogger(__name__)


def _print(data: Any) -> None:
    print(json.dumps(data, indent=2, default=str, ensure_ascii=False))


def _exit_code(status: str) -> int:
    """Exit code for a job or ingestion status (`succeeded`, `partial`, `failed`, ...)."""
    from app.jobs.runner import EXIT_CODES, JobStatus

    return EXIT_CODES[JobStatus(status)]


def _run_catalog_writer(run: Callable[[], Any]) -> int:
    """Run a catalog ingestion under the shared catalog lock (the same one the jobs take)."""
    from app.jobs.runner import CATALOG_LOCK, advisory_lock

    with advisory_lock(make_session_factory(), CATALOG_LOCK) as acquired:
        if not acquired:
            logger.warning("catalog ingestion skipped: lock held", extra={"lock": CATALOG_LOCK})
            _print({"status": "skipped", "reason": "already running", "lock": CATALOG_LOCK})
            return _exit_code("skipped")
        result = run()
    _print(result.__dict__ | {"status": result.status.value})
    return _exit_code(result.status.value)


def cmd_db_check(_: argparse.Namespace) -> int:
    ok = check_database(get_engine())
    _print({"database": "ok" if ok else "unavailable"})
    return 0 if ok else 1


def cmd_ingest_musicbrainz(args: argparse.Namespace) -> int:
    from app.ingestion.musicbrainz_pipeline import MusicBrainzIngestion
    from app.integrations.musicbrainz import MusicBrainzClient
    from app.jobs.runner import catalog_group_mbids, read_watchlist

    settings = get_settings()
    mbids = list(args.artist_mbid or [])
    if args.from_watchlist:
        mbids += read_watchlist(settings.watchlist_path)
    if args.from_catalog:
        mbids += catalog_group_mbids(make_session_factory())
    if not mbids:
        print(
            "No artist MBIDs given (use --artist-mbid, --from-watchlist or --from-catalog).",
            file=sys.stderr,
        )
        return 2
    client = MusicBrainzClient(settings)
    try:
        return _run_catalog_writer(
            lambda: MusicBrainzIngestion(
                client, make_session_factory(), settings.release_types
            ).run(mbids)
        )
    finally:
        client.close()


def cmd_ingest_catalog(args: argparse.Namespace) -> int:
    from app.ingestion.catalog_pipeline import CatalogImport
    from app.integrations.musicbrainz import MusicBrainzClient

    client = MusicBrainzClient(get_settings())
    try:
        return _run_catalog_writer(
            lambda: CatalogImport(client, make_session_factory()).run(args.query, limit=args.limit)
        )
    finally:
        client.close()


def cmd_ingest_albums(args: argparse.Namespace) -> int:
    from app.ingestion.album_catalog import AlbumCatalogIngestion
    from app.integrations.musicbrainz import MusicBrainzClient

    settings = get_settings()
    client = MusicBrainzClient(settings)
    try:
        ids = [uuid.UUID(a) for a in args.artist_id] if args.artist_id else None
        return _run_catalog_writer(
            lambda: AlbumCatalogIngestion(
                client, make_session_factory(), settings.release_types
            ).run(ids, limit=args.limit)
        )
    finally:
        client.close()


def cmd_ingest_spotify_catalog(args: argparse.Namespace) -> int:
    from app.jobs.runner import SPOTIFY_STORAGE_BLOCKED

    _print({"status": "blocked", "reason": SPOTIFY_STORAGE_BLOCKED})
    return _exit_code("blocked")


def cmd_ingest_apple_music_charts(args: argparse.Namespace) -> int:
    from app.ingestion.apple_music_charts import AppleMusicChartIngestion
    from app.integrations.apple_music import AppleMusicClient

    settings = get_settings()
    client = AppleMusicClient(settings)
    try:
        result = AppleMusicChartIngestion(
            client,
            make_session_factory(),
            args.storefront or settings.apple_music_storefront_list,
            limit=settings.apple_music_chart_limit,
            max_pages=settings.apple_music_max_pages,
        ).run()
    finally:
        client.close()
    _print(result.__dict__)
    return _exit_code(result.status)


def cmd_ingest_spotify(args: argparse.Namespace) -> int:
    from app.jobs.runner import SPOTIFY_STORAGE_BLOCKED

    _print({"status": "blocked", "reason": SPOTIFY_STORAGE_BLOCKED})
    return _exit_code("blocked")


def cmd_link_spotify(args: argparse.Namespace) -> int:
    from app.ingestion.spotify_pipeline import link_spotify_album, link_spotify_artist

    with session_scope() as session:
        if args.kind == "album":
            entity = link_spotify_album(session, uuid.UUID(args.entity_id), args.spotify_id)
            _print({"album_id": entity.id, "spotify_album_id": entity.spotify_album_id})
        else:
            artist = link_spotify_artist(session, uuid.UUID(args.entity_id), args.spotify_id)
            _print({"artist_id": artist.id, "spotify_artist_id": artist.spotify_artist_id})
    return 0


def cmd_jobs_list(_: argparse.Namespace) -> int:
    from app.jobs.runner import JOBS

    settings = get_settings()
    _print(
        [
            {
                "name": spec.name,
                "description": spec.description,
                "enabled": spec.name in settings.enabled_jobs,
                "requires_youtube_compliance": spec.requires_youtube_compliance,
                "blocked_reason": spec.blocked_reason,
            }
            for spec in JOBS.values()
        ]
    )
    return 0


def cmd_jobs_run(args: argparse.Namespace) -> int:
    from app.jobs.runner import EXIT_CODES, run_job

    outcome = run_job(args.name, get_settings(), make_session_factory(), dry_run=args.dry_run)
    _print({"job": outcome.job, "status": outcome.status.value, "detail": outcome.detail})
    return EXIT_CODES[outcome.status]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kpop", description="K-pop ML data foundation CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("db-check", help="Check database connectivity").set_defaults(func=cmd_db_check)

    ingest = sub.add_parser("ingest", help="Run an ingestion pipeline").add_subparsers(
        dest="source", required=True
    )
    mb = ingest.add_parser("musicbrainz", help="Ingest artists + release groups from MusicBrainz")
    mb.add_argument("--artist-mbid", action="append", help="MusicBrainz artist MBID (repeatable)")
    mb.add_argument("--from-watchlist", action="store_true", help="Also read WATCHLIST_PATH")
    mb.add_argument(
        "--from-catalog", action="store_true", help="Also every group imported by `ingest catalog`"
    )
    mb.set_defaults(func=cmd_ingest_musicbrainz)
    cat = ingest.add_parser("catalog", help="Import K-pop groups + members from MusicBrainz")
    cat.add_argument("--query", help="MusicBrainz artist search (default: k-pop groups 2012+)")
    cat.add_argument("--limit", type=int, help="Import at most N groups")
    cat.set_defaults(func=cmd_ingest_catalog)
    alb = ingest.add_parser(
        "albums", help="Album catalog (+ Cover Art Archive covers) for catalog groups"
    )
    alb.add_argument("--artist-id", action="append", help="Limit to artist UUID (repeatable)")
    alb.add_argument("--limit", type=int, help="At most N groups (ordered by name)")
    alb.set_defaults(func=cmd_ingest_albums)
    spc = ingest.add_parser(
        "spotify-catalog", help="Sync Spotify artist + album links for catalog artists"
    )
    spc.add_argument("--artist-id", action="append", help="Limit to artist UUID (repeatable)")
    spc.set_defaults(func=cmd_ingest_spotify_catalog)
    sp = ingest.add_parser("spotify-snapshot", help="Snapshot Spotify metrics for linked albums")
    sp.add_argument("--album-id", action="append", help="Limit to album UUID (repeatable)")
    sp.set_defaults(func=cmd_ingest_spotify)
    am = ingest.add_parser(
        "apple-music-charts", help="Snapshot Apple Music album charts (default storefronts kr,id)"
    )
    am.add_argument("--storefront", action="append", help="ISO 3166 alpha-2 code (repeatable)")
    am.set_defaults(func=cmd_ingest_apple_music_charts)

    link = sub.add_parser("link-spotify", help="Manually map an album/artist to a Spotify ID")
    link.add_argument("kind", choices=["album", "artist"])
    link.add_argument("entity_id", help="Internal album/artist UUID")
    link.add_argument("spotify_id", help="22-character Spotify ID")
    link.set_defaults(func=cmd_link_spotify)

    jobs = sub.add_parser("jobs", help="Scheduled jobs").add_subparsers(
        dest="action", required=True
    )
    jobs.add_parser("list", help="List jobs and their status").set_defaults(func=cmd_jobs_list)
    run = jobs.add_parser("run", help="Run one job (used by the cron scheduler)")
    run.add_argument("name")
    run.add_argument("--dry-run", action="store_true")
    run.set_defaults(func=cmd_jobs_run)
    return parser


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    # Logs go to stderr so stdout carries only the JSON result (parseable by a wrapper script).
    configure_logging(settings.log_level, settings.log_format, stream=sys.stderr)
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except (AppError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
