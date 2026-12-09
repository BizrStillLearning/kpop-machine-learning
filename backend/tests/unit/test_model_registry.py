"""Model registry: configuration, artifact checks and load-once caching (no database)."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from app.ml.registry import ModelRegistry
from tests.ml_fixtures import make_synthetic_artifacts, set_gate


@pytest.fixture(scope="module")
def artifacts(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    return make_synthetic_artifacts(tmp_path_factory.mktemp("registry"))


def test_not_configured_is_unavailable() -> None:
    states = ModelRegistry({"7d": "", "30d": ""}).states()
    assert {h: s.reason_code for h, s in states.items()} == {
        "7d": "NOT_CONFIGURED",
        "30d": "NOT_CONFIGURED",
    }
    assert not any(s.available for s in states.values())


def test_loads_valid_artifacts(artifacts: dict[str, Path]) -> None:
    states = ModelRegistry({h: str(p) for h, p in artifacts.items()}).states()
    for horizon in ("7d", "30d"):
        assert states[horizon].available
        assert states[horizon].model.model_version.endswith(horizon)
        assert states[horizon].loaded_at is not None


def test_loads_each_artifact_only_once(
    artifacts: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    import kpop_ml.inference as inference

    calls: list[str] = []
    real = inference.load_artifact

    def counting(path: Path, horizon: str):  # type: ignore[no-untyped-def]
        calls.append(horizon)
        return real(path, horizon)

    monkeypatch.setattr(inference, "load_artifact", counting)
    registry = ModelRegistry({h: str(p) for h, p in artifacts.items()})
    for _ in range(5):
        registry.states()
        registry.get("7d")
    assert sorted(calls) == ["30d", "7d"]


def test_rejected_and_missing_artifacts(artifacts: dict[str, Path], tmp_path: Path) -> None:
    gated = tmp_path / "gated"
    shutil.copytree(artifacts["7d"], gated)
    set_gate(gated, eligible=False)
    states = ModelRegistry({"7d": str(gated), "30d": str(tmp_path / "missing")}).states()
    assert states["7d"].reason_code == "PROMOTION_GATE_NOT_PASSED"
    assert states["30d"].reason_code == "ARTIFACT_NOT_FOUND"
    # a 7d artifact configured as 30d is refused
    swapped = ModelRegistry({"7d": "", "30d": str(artifacts["7d"])}).get("30d")
    assert swapped.reason_code == "HORIZON_MISMATCH"
    # messages never expose the configured filesystem path
    for state in (*states.values(), swapped):
        assert str(tmp_path) not in (state.message or "")


def test_missing_ml_runtime(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setitem(sys.modules, "kpop_ml.inference", None)  # import raises ImportError
    state = ModelRegistry({"7d": str(tmp_path), "30d": ""}).get("7d")
    assert state.reason_code == "ML_RUNTIME_MISSING"
