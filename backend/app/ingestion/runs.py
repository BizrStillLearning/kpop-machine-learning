"""Tracking of `ingestion_runs` (provenance + status), committed independently of the data work."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.enums import IngestionSource, IngestionStatus
from app.db.models import IngestionRun

logger = logging.getLogger(__name__)
MAX_ERROR_SUMMARY_CHARS = 4000
MAX_LISTED_ERRORS = 20


@dataclass
class RunStats:
    processed: int = 0
    failed: int = 0
    errors: list[str] = field(default_factory=list)

    def record_error(self, message: str) -> None:
        self.failed += 1
        if len(self.errors) < MAX_LISTED_ERRORS:
            self.errors.append(message)

    def final_status(self) -> IngestionStatus:
        if self.failed == 0:
            return IngestionStatus.SUCCEEDED
        if self.processed == 0:
            return IngestionStatus.FAILED
        return IngestionStatus.PARTIAL

    def summary(self) -> str | None:
        if not self.failed:
            return None
        lines = [f"{self.failed} record(s) failed"] + self.errors
        if self.failed > len(self.errors):
            lines.append(f"... {self.failed - len(self.errors)} more")
        return "\n".join(lines)[:MAX_ERROR_SUMMARY_CHARS]


class IngestionRunTracker:
    """Creates a `running` row up front and finalizes it, each in its own short transaction,
    so the run status survives even if the data transaction rolls back."""

    def __init__(self, factory: sessionmaker[Session], source: IngestionSource) -> None:
        self._factory = factory
        self.source = source
        self.run_id: uuid.UUID | None = None
        self.stats = RunStats()

    def start(self) -> uuid.UUID:
        with self._factory() as session, session.begin():
            run = IngestionRun(source_name=self.source.value, status=IngestionStatus.RUNNING.value)
            session.add(run)
            session.flush()
            self.run_id = run.id
        logger.info(
            "ingestion run started", extra={"source": self.source.value, "run_id": str(self.run_id)}
        )
        return self.run_id

    def finish(self, *, fatal_error: str | None = None) -> IngestionStatus:
        status = IngestionStatus.FAILED if fatal_error else self.stats.final_status()
        summary = self.stats.summary()
        if fatal_error:
            summary = (fatal_error + ("\n" + summary if summary else ""))[:MAX_ERROR_SUMMARY_CHARS]
        with self._factory() as session, session.begin():
            run = session.get(IngestionRun, self.run_id)
            assert run is not None
            run.status = status.value
            run.records_processed = self.stats.processed
            run.error_summary = summary
            run.finished_at = func.now()  # DB clock, same as started_at default
        logger.info(
            "ingestion run finished",
            extra={
                "source": self.source.value,
                "run_id": str(self.run_id),
                "status": status.value,
                "processed": self.stats.processed,
                "failed": self.stats.failed,
            },
        )
        return status


def last_successful_ingestion(session: Session) -> dict[str, datetime | None]:
    """Latest finished_at per source among runs that persisted data (succeeded or partial)."""
    rows = session.execute(
        select(IngestionRun.source_name, func.max(IngestionRun.finished_at))
        .where(
            IngestionRun.status.in_(
                [IngestionStatus.SUCCEEDED.value, IngestionStatus.PARTIAL.value]
            )
        )
        .group_by(IngestionRun.source_name)
    ).all()
    found = {name: ts for name, ts in rows}
    return {source.value: found.get(source.value) for source in IngestionSource}
