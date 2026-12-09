"""Loads the configured sales-prediction models once per process and keeps them in memory.

Loading is lazy (first request that needs a model) and guarded by a lock, so requests never
reload artifacts. The outcome, including a rejection, is cached until the process restarts:
after replacing or fixing an artifact, restart the API.

``kpop_ml`` (and scikit-learn) is an optional dependency of the API: without it every horizon
reports ``ML_RUNTIME_MISSING`` and the rest of the API keeps working.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

logger = logging.getLogger("app.ml")

HORIZONS: tuple[str, ...] = ("7d", "30d")


@dataclass(frozen=True)
class ModelState:
    horizon: str
    status: Literal["AVAILABLE", "UNAVAILABLE"]
    reason_code: str | None = None
    message: str | None = None
    model: Any = None  # kpop_ml.inference.LoadedModel when AVAILABLE
    loaded_at: datetime | None = None

    @property
    def available(self) -> bool:
        return self.status == "AVAILABLE"


def _unavailable(horizon: str, code: str, message: str) -> ModelState:
    return ModelState(horizon, "UNAVAILABLE", code, message)


class ModelRegistry:
    def __init__(self, paths: dict[str, str]) -> None:
        self._paths = dict(paths)
        self._states: dict[str, ModelState] | None = None
        self._lock = threading.Lock()

    def states(self) -> dict[str, ModelState]:
        if self._states is None:
            with self._lock:
                if self._states is None:
                    self._states = {h: self._load(h) for h in HORIZONS}
        return self._states

    def get(self, horizon: str) -> ModelState:
        return self.states()[horizon]

    def _load(self, horizon: str) -> ModelState:
        path = self._paths.get(horizon, "")
        if not path:
            return _unavailable(
                horizon,
                "NOT_CONFIGURED",
                "No approved model artifact is configured for this horizon.",
            )
        try:
            from kpop_ml.inference import ArtifactError, load_artifact
        except ImportError:
            return _unavailable(
                horizon,
                "ML_RUNTIME_MISSING",
                "The ML runtime (kpop_ml / scikit-learn) is not installed in the API environment.",
            )
        try:
            loaded = load_artifact(Path(path), horizon)
        except ArtifactError as exc:
            logger.warning("model artifact rejected", extra={"horizon": horizon, "code": exc.code})
            return _unavailable(horizon, exc.code, exc.message)
        except Exception as exc:  # unexpected loader failure: never crash the API
            logger.error(
                "model artifact could not be loaded",
                extra={"horizon": horizon, "error_type": type(exc).__name__},
            )
            return _unavailable(horizon, "LOAD_FAILED", "The model artifact could not be loaded.")
        logger.info(
            "model loaded", extra={"horizon": horizon, "model_version": loaded.model_version}
        )
        return ModelState(horizon, "AVAILABLE", model=loaded, loaded_at=datetime.now(UTC))
