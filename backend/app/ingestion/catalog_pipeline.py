"""K-pop group catalog import from MusicBrainz: Discover -> Fetch -> Validate -> Normalize -> Store.

- Discover: MusicBrainz artist search (default: groups tagged `k-pop`, one query per begin year
  from 2012, because search results are capped at 500 per query). The repository ships no
  built-in artist list; the catalog is whatever MusicBrainz holds.
- Fetch: one lookup per group with aliases + member/label/URL relations (1 req/s limiter).
- Normalize: pure function, no I/O. Unknown values stay NULL — nothing is guessed.
- Store: one transaction per group (upsert by MusicBrainz ID => idempotent). Membership rows of
  a group are replaced with the current MusicBrainz relations on every sync.

Data notes (also in docs/DATA_DOCUMENTATION.md):
- `group_category` is read only from the MusicBrainz disambiguation text ("girl group", ...).
- `agency_name` is the earliest still-active MusicBrainz "recording contract" label — a proxy for
  the agency, not an authoritative agency record.
- Generation is NOT stored: it is derived from `debut_year` at read time (industry convention).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from sqlalchemy import delete
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError
from app.db.enums import GroupCategory, IngestionSource
from app.db.models import Artist, ArtistLabelRelation, ArtistMembership
from app.ingestion import normalize as nz
from app.ingestion.musicbrainz_pipeline import IngestionResult, _spotify_from_relations
from app.ingestion.resolution import NormalizedArtist, upsert_artist
from app.ingestion.runs import IngestionRunTracker
from app.integrations.musicbrainz import PAGE_SIZE, MusicBrainzClient
from app.schemas.external.musicbrainz import MBArtist

logger = logging.getLogger(__name__)

SOURCE = "musicbrainz"
CATALOG_MIN_DEBUT_YEAR = 2012
MAX_SEARCH_DEPTH = 500  # MusicBrainz rejects offset + limit > 500 with HTTP 400


def default_catalog_queries(today: date | None = None) -> list[str]:
    """One query per begin year; `[Y TO Y+1}` matches dates in year Y (string range)."""
    last = (today or datetime.now(UTC).date()).year
    return [
        f'type:group AND tag:"k-pop" AND begin:[{y} TO {y + 1}}}'
        for y in range(CATALOG_MIN_DEBUT_YEAR, last + 1)
    ]


@dataclass(frozen=True)
class NormalizedMember:
    musicbrainz_id: str
    name: str
    artist_type: str | None
    begin: str | None
    end: str | None
    ended: bool
    attributes: tuple[str, ...]


@dataclass(frozen=True)
class NormalizedLabel:
    musicbrainz_id: str
    name: str
    relation_type: str
    begin: str | None
    end: str | None
    ended: bool


@dataclass(frozen=True)
class NormalizedGroup:
    musicbrainz_id: str
    name: str
    aliases: tuple[str, ...]
    disambiguation: str | None
    country: str | None
    debut_year: int | None
    debut_date: date | None
    ended: bool | None
    group_category: str | None
    group_category_source: str | None
    agency_name: str | None
    official_url: str | None
    spotify_artist_id: str | None
    youtube_channel_id: str | None
    members: tuple[NormalizedMember, ...] = field(default=())
    labels: tuple[NormalizedLabel, ...] = field(default=())


def group_category_from_text(text: str | None) -> str | None:
    lowered = (text or "").lower()
    if "girl group" in lowered:
        return GroupCategory.GIRL_GROUP.value
    if "boy group" in lowered or "boy band" in lowered:
        return GroupCategory.BOY_GROUP.value
    if "co-ed" in lowered or "coed" in lowered or "mixed-gender" in lowered:
        return GroupCategory.COED_GROUP.value
    return None


_CATEGORY_TAGS = {
    "girl group": GroupCategory.GIRL_GROUP.value,
    "boy group": GroupCategory.BOY_GROUP.value,
    "boy band": GroupCategory.BOY_GROUP.value,
    "co-ed group": GroupCategory.COED_GROUP.value,
    "mixed-gender group": GroupCategory.COED_GROUP.value,
}


def group_category_with_source(payload: MBArtist) -> tuple[str | None, str | None]:
    """Disambiguation text first; else community tags, only when they agree on one category."""
    from_text = group_category_from_text(payload.disambiguation)
    if from_text:
        return from_text, "musicbrainz_disambiguation"
    tagged = {
        _CATEGORY_TAGS[t.name.strip().lower()]
        for t in payload.tags
        if t.count > 0 and t.name.strip().lower() in _CATEGORY_TAGS
    }
    if len(tagged) == 1:
        return tagged.pop(), "musicbrainz_tag"
    return None, None  # no or conflicting evidence: stays unknown


def _year(value: str | None) -> int | None:
    if value and len(value) >= 4 and value[:4].isdigit():
        return int(value[:4])
    return None


def normalize_group(payload: MBArtist) -> NormalizedGroup:
    mbid = nz.normalize_mbid(payload.id)
    name = nz.normalize_text(payload.name)
    if not mbid or not name:
        raise ValueError(f"artist payload missing valid id/name: {payload.id!r}")
    if (payload.type or "").lower() != "group":
        raise ValueError(f"artist {mbid} is not a group (type={payload.type!r})")

    aliases = sorted(
        {a for a in (nz.normalize_text(x.name) for x in payload.aliases) if a and a != name}
    )
    life = payload.life_span
    official_url = youtube_channel_id = None
    for rel in payload.relations:
        if rel.url is None or rel.ended:
            continue
        if rel.type == "official homepage" and official_url is None:
            official_url = rel.url.resource
        if rel.type == "youtube" and youtube_channel_id is None:
            youtube_channel_id = nz.youtube_channel_id_from_url(rel.url.resource)

    contracts = sorted(
        (rel.begin or "9999", rel.label.name)
        for rel in payload.relations
        if rel.type == "recording contract" and rel.label is not None and not rel.ended
    )
    members = tuple(
        NormalizedMember(
            musicbrainz_id=member_id,
            name=member_name,
            artist_type=nz.normalize_artist_type(rel.artist.type),
            begin=rel.begin,
            end=rel.end,
            ended=bool(rel.ended),
            attributes=tuple(rel.attributes),
        )
        for rel in payload.relations
        if rel.type == "member of band" and rel.direction == "backward" and rel.artist is not None
        for member_id, member_name in [
            (nz.normalize_mbid(rel.artist.id), nz.normalize_text(rel.artist.name))
        ]
        if member_id and member_name and member_id != mbid
    )
    labels = tuple(
        NormalizedLabel(
            musicbrainz_id=label_id,
            name=label_name,
            relation_type=rel.type,
            begin=rel.begin,
            end=rel.end,
            ended=bool(rel.ended),
        )
        for rel in payload.relations
        if rel.label is not None and rel.type
        for label_id, label_name in [
            (nz.normalize_mbid(rel.label.id), nz.normalize_text(rel.label.name))
        ]
        if label_id and label_name
    )
    category, category_source = group_category_with_source(payload)
    return NormalizedGroup(
        musicbrainz_id=mbid,
        name=name,
        aliases=tuple(aliases),
        disambiguation=nz.normalize_text(payload.disambiguation),
        country=(payload.country or "").upper() or None,
        debut_year=_year(life.begin if life else None),
        debut_date=nz.parse_full_date(life.begin if life else None),
        ended=life.ended if life else None,
        group_category=category,
        group_category_source=category_source,
        agency_name=nz.normalize_text(contracts[0][1]) if contracts else None,
        official_url=official_url,
        spotify_artist_id=_spotify_from_relations(
            [r for r in payload.relations if not r.ended], "artist"
        ),
        youtube_channel_id=youtube_channel_id,
        members=members,
        labels=labels,
    )


def store_group(session: Session, data: NormalizedGroup, synced_at: datetime) -> Artist:
    artist = upsert_artist(
        session,
        NormalizedArtist(
            musicbrainz_id=data.musicbrainz_id,
            name=data.name,
            artist_type="group",
            spotify_artist_id=data.spotify_artist_id,
        ),
    )
    artist.aliases = list(data.aliases) or None
    artist.disambiguation = data.disambiguation
    artist.country = data.country
    artist.debut_year = data.debut_year
    artist.ended = data.ended
    artist.group_category = data.group_category
    artist.group_category_source = data.group_category_source
    artist.official_url = data.official_url
    if data.debut_date is not None:
        artist.debut_date = data.debut_date
    if data.agency_name is not None:
        artist.agency_name = data.agency_name[:255]
    artist.youtube_channel_id = data.youtube_channel_id
    artist.catalog_synced_at = synced_at
    session.flush()

    session.execute(delete(ArtistLabelRelation).where(ArtistLabelRelation.artist_id == artist.id))
    for label in data.labels:
        session.add(
            ArtistLabelRelation(
                artist_id=artist.id,
                label_mbid=label.musicbrainz_id,
                label_name=label.name[:255],
                relation_type=label.relation_type[:64],
                begin=label.begin,
                end=label.end,
                ended=label.ended,
                source="musicbrainz",
                synced_at=synced_at,
            )
        )
    session.execute(delete(ArtistMembership).where(ArtistMembership.group_id == artist.id))
    for member in data.members:
        person = upsert_artist(
            session,
            NormalizedArtist(
                musicbrainz_id=member.musicbrainz_id,
                name=member.name,
                artist_type=member.artist_type,
            ),
        )
        session.add(
            ArtistMembership(
                group_id=artist.id,
                member_id=person.id,
                begin=member.begin,
                end=member.end,
                ended=member.ended,
                attributes=list(member.attributes) or None,
                source=SOURCE,
                synced_at=synced_at,
            )
        )
    session.flush()
    return artist


@dataclass
class CatalogResult(IngestionResult):
    discovered: int = 0
    search_total: int = 0
    truncated_queries: list[str] = field(default_factory=list)


class CatalogImport:
    def __init__(
        self,
        client: MusicBrainzClient,
        factory: sessionmaker[Session],
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.client = client
        self.factory = factory
        self.now = now

    def discover(
        self, queries: list[str], limit: int | None = None
    ) -> tuple[list[str], int, list[str]]:
        """Return (group MBIDs passing the type/debut filter, total hits, truncated queries)."""
        found: list[str] = []
        total = 0
        truncated: list[str] = []
        for query in queries:
            done, hits, cut = self._discover_one(query, found, limit)
            total += hits
            if cut:
                truncated.append(query)
            if done:
                break
        return found, total, truncated

    def _discover_one(
        self, query: str, found: list[str], limit: int | None
    ) -> tuple[bool, int, bool]:
        offset = 0
        while True:
            page = self.client.search_artists(query, offset=offset)
            for hit in page.artists:
                mbid = nz.normalize_mbid(hit.id)
                year = _year(hit.life_span.begin if hit.life_span else None)
                if (
                    mbid
                    and (hit.type or "").lower() == "group"
                    and year is not None
                    and year >= CATALOG_MIN_DEBUT_YEAR
                    and mbid not in found
                ):
                    found.append(mbid)
                    if limit is not None and len(found) >= limit:
                        return True, page.count, False
            offset += PAGE_SIZE
            if not page.artists or offset >= page.count:
                return False, page.count, False
            if offset + PAGE_SIZE > MAX_SEARCH_DEPTH:
                logger.warning("search result depth cap reached", extra={"query": query})
                return False, page.count, True

    def run(self, query: str | None = None, *, limit: int | None = None) -> CatalogResult:
        tracker = IngestionRunTracker(self.factory, IngestionSource.MUSICBRAINZ)
        run_id = tracker.start()
        try:
            queries = [query] if query else default_catalog_queries(self.now().date())
            mbids, total, truncated = self.discover(queries, limit)
            for mbid in mbids:
                try:
                    data = normalize_group(self.client.get_artist_catalog(mbid))
                    with self.factory() as session, session.begin():
                        store_group(session, data, self.now())
                    tracker.stats.processed += 1
                except (AppError, ValueError, SQLAlchemyError) as exc:
                    tracker.stats.record_error(f"group {mbid}: {exc}")
        except Exception as exc:
            tracker.finish(fatal_error=f"{type(exc).__name__}: {exc}")
            logger.exception("catalog import aborted", extra={"run_id": str(run_id)})
            raise
        status = tracker.finish()
        return CatalogResult(
            str(run_id),
            status,
            tracker.stats.processed,
            tracker.stats.failed,
            discovered=len(mbids),
            search_total=total,
            truncated_queries=truncated,
        )
