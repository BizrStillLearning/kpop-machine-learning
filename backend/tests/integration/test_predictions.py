"""Stage 4 prediction endpoints on the real test DB.

Models here are SYNTHETIC test fixtures (tests/ml_fixtures.py); only response contracts and
error handling are asserted, never the predicted values themselves.
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_session, settings_dep
from app.core.config import Settings
from app.db.models import Album, Artist, SalesObservation
from app.main import create_app
from tests.conftest import make_settings
from tests.helpers import make_album, make_artist
from tests.ml_fixtures import make_synthetic_artifacts, set_gate

pytestmark = pytest.mark.db

URL = "/api/v1/predictions/sales"


@pytest.fixture(scope="module")
def artifacts(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    return make_synthetic_artifacts(tmp_path_factory.mktemp("serving"))


def _client(factory: sessionmaker[Session], settings: Settings) -> TestClient:
    app = create_app(settings)

    def session_dep() -> Iterator[Session]:
        with factory() as s:
            yield s

    app.dependency_overrides[get_session] = session_dep
    app.dependency_overrides[settings_dep] = lambda: settings
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def no_model_client(factory: sessionmaker[Session]) -> TestClient:
    return _client(factory, make_settings())


@pytest.fixture
def client(factory: sessionmaker[Session], artifacts: dict[str, Path]) -> TestClient:
    return _client(
        factory,
        make_settings(
            ml_model_7d_path=str(artifacts["7d"]), ml_model_30d_path=str(artifacts["30d"])
        ),
    )


def _obs(album: Album, days: int, count: int, source: str = "hanteo") -> SalesObservation:
    assert album.release_date is not None
    return SalesObservation(
        album_id=album.id,
        chart_source=source,
        granularity=f"release_{days}d",
        period_start=album.release_date,
        period_end=album.release_date + timedelta(days=days - 1),
        sales_count=count,
        is_cumulative=True,
        data_origin="TEST FIXTURE",
        license_reference="tests only",
        observed_at=datetime(2024, 1, 1, tzinfo=UTC),
    )


@pytest.fixture
def catalog(session: Session) -> dict[str, Any]:
    """Synthetic catalog (test-only names)."""
    debut_artist = make_artist(session, "Debut Test Group", artist_type="group")
    comeback = make_artist(
        session, "Comeback Test Soloist", artist_type="person", debut_date=date(2019, 3, 1)
    )
    nohistory = make_artist(session, "No History Test Group", artist_type="group")
    albums = {
        "debut": make_album(
            session, debut_artist, "Debut EP", release_type="ep", release_date=date(2025, 4, 2)
        ),
        "prior": make_album(
            session,
            comeback,
            "Prior Album",
            release_type="album",
            release_date=date(2024, 1, 10),
            track_count=10,
        ),
        "comeback": make_album(
            session,
            comeback,
            "Comeback EP",
            release_type="ep",
            release_date=date(2025, 2, 3),
            track_count=6,
        ),
        "nh_prior": make_album(
            session, nohistory, "Old", release_type="ep", release_date=date(2023, 5, 1)
        ),
        "nh_new": make_album(
            session, nohistory, "New", release_type="ep", release_date=date(2025, 5, 1)
        ),
        "undated": make_album(session, debut_artist, "Undated", release_type="ep"),
        "untyped": make_album(
            session, make_artist(session, "Untyped Test"), "Untyped", release_date=date(2025, 1, 1)
        ),
    }
    session.add_all(
        [
            _obs(albums["prior"], 7, 52000),
            _obs(albums["prior"], 30, 80000),
            _obs(albums["prior"], 7, 61000, source="circle"),  # other source: never mixed
            _obs(albums["comeback"], 7, 999999),  # the target album's own sales: never an input
        ]
    )
    session.commit()
    return {k: str(v.id) for k, v in albums.items()}


# -- status ------------------------------------------------------------------------------------
def test_models_active_without_artifacts(no_model_client: TestClient) -> None:
    r = no_model_client.get("/api/v1/models/active")
    assert r.status_code == 200
    body = r.json()
    assert body["feature_status"] == "UNAVAILABLE"
    assert [(m["horizon"], m["status"], m["reason_code"]) for m in body["models"]] == [
        ("7d", "UNAVAILABLE", "NOT_CONFIGURED"),
        ("30d", "UNAVAILABLE", "NOT_CONFIGURED"),
    ]
    assert all(m["model_version"] is None for m in body["models"])
    assert "not an actual sales figure" in body["disclaimer"]
    assert body["limitations"]


def test_models_active_with_artifacts(client: TestClient) -> None:
    body = client.get("/api/v1/models/active").json()
    assert body["feature_status"] == "AVAILABLE"
    for model in body["models"]:
        assert model["status"] == "AVAILABLE"
        assert model["model_version"].endswith(model["horizon"])
        assert model["artifact_label"] == "RESEARCH_ONLY"
        assert model["target_source"] == "hanteo"
        assert model["dataset"]["license"] == "SYNTHETIC-TEST-FIXTURE"
        assert model["test_metrics"]["rmsle"] is not None
        assert model["test_period"]["start"] <= model["test_period"]["end"]
        assert {"log_p10", "log_p90"} <= set(model["residual_log_quantiles"])


def test_partial_and_rejected_models(
    factory: sessionmaker[Session], artifacts: dict[str, Path], tmp_path: Path, catalog: dict
) -> None:
    import shutil

    gated = tmp_path / "gated"
    shutil.copytree(artifacts["30d"], gated)
    set_gate(gated, eligible=False)
    client = _client(
        factory,
        make_settings(ml_model_7d_path=str(artifacts["7d"]), ml_model_30d_path=str(gated)),
    )
    status = client.get("/api/v1/models/active").json()
    assert status["feature_status"] == "PARTIAL"
    assert status["models"][1]["reason_code"] == "PROMOTION_GATE_NOT_PASSED"

    r = client.post(URL, json={"album_id": catalog["debut"]})
    assert r.status_code == 200
    seven, thirty = r.json()["results"]
    assert seven["status"] == "OK"
    assert thirty == {
        **thirty,
        "status": "MODEL_UNAVAILABLE",
        "reason_code": "PROMOTION_GATE_NOT_PASSED",
        "estimated_sales": None,
    }


# -- validation / not found / unavailable ------------------------------------------------------
@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"album_id": "not-a-uuid"},
        {"album_id": str(uuid.uuid4()), "horizons": []},
        {"album_id": str(uuid.uuid4()), "horizons": ["14d"]},
        {"album_id": str(uuid.uuid4()), "horizons": ["7d", "7d"]},
        {"album_id": str(uuid.uuid4()), "extra": 1},
    ],
)
def test_invalid_input(client: TestClient, payload: dict) -> None:
    r = client.post(URL, json=payload)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_album_not_found(client: TestClient, no_model_client: TestClient) -> None:
    for c in (client, no_model_client):
        r = c.post(URL, json={"album_id": str(uuid.uuid4())})
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "NOT_FOUND"


def test_model_unavailable(no_model_client: TestClient, catalog: dict) -> None:
    r = no_model_client.post(URL, json={"album_id": catalog["debut"]})
    assert r.status_code == 503
    err = r.json()["error"]
    assert err["code"] == "MODEL_UNAVAILABLE"
    assert [m["reason_code"] for m in err["details"]["models"]] == [
        "NOT_CONFIGURED",
        "NOT_CONFIGURED",
    ]


# -- predictions -------------------------------------------------------------------------------
def test_debut_prediction_both_horizons(client: TestClient, catalog: dict) -> None:
    r = client.post(URL, json={"album_id": catalog["debut"]})
    assert r.status_code == 200
    body = r.json()
    assert body["album"]["title"] == "Debut EP"
    assert datetime.fromisoformat(body["predicted_at"]).tzinfo is not None
    assert [x["horizon"] for x in body["results"]] == ["7d", "30d"]
    for res, days in zip(body["results"], (7, 30), strict=True):
        assert res["status"] == "OK"
        assert isinstance(res["estimated_sales"], int) and res["estimated_sales"] >= 0
        assert res["estimate_range"]["lower"] <= res["estimate_range"]["upper"]
        assert res["model_version"].endswith(res["horizon"])
        assert res["target_window"] == {
            "start": "2025-04-02",
            "end": (date(2025, 4, 2) + timedelta(days=days - 1)).isoformat(),
        }
        inputs = res["inputs"]
        assert inputs["is_debut"] == 1.0 and inputs["album_type"] == "mini"
        assert inputs["prev_log_sales"] is None  # unknown stays null, never 0
        assert set(res["missing_optional_inputs"]) == {"track_count", "artist_debut_date"}


def test_single_horizon_request(client: TestClient, catalog: dict) -> None:
    body = client.post(URL, json={"album_id": catalog["debut"], "horizons": ["30d"]}).json()
    assert [x["horizon"] for x in body["results"]] == ["30d"]


def test_comeback_uses_only_prior_release_aligned_sales(client: TestClient, catalog: dict) -> None:
    body = client.post(URL, json={"album_id": catalog["comeback"]}).json()
    seven, thirty = body["results"]
    assert seven["status"] == thirty["status"] == "OK"
    # hanteo history of the prior album; circle row and the album's own sales are ignored
    assert math.isclose(seven["inputs"]["prev_log_sales"], math.log1p(52000))
    assert math.isclose(thirty["inputs"]["prev_log_sales"], math.log1p(80000))
    assert seven["inputs"]["n_prior_releases"] == 1.0
    assert seven["inputs"]["artist_type"] == "soloist"
    assert seven["inputs"]["career_days"] == (date(2025, 2, 3) - date(2019, 3, 1)).days
    assert seven["missing_optional_inputs"] == []


def test_insufficient_data_is_explicit(client: TestClient, catalog: dict) -> None:
    cases = {
        "nh_new": ("SALES_HISTORY_MISSING", ["prev_log_sales", "artist_mean_log_sales"]),
        "undated": ("RELEASE_DATE_MISSING", ["release_date"]),
        "untyped": ("ALBUM_TYPE_MISSING", ["album_type"]),
    }
    for key, (code, missing) in cases.items():
        r = client.post(URL, json={"album_id": catalog[key]})
        assert r.status_code == 200, key
        for res in r.json()["results"]:
            assert res["status"] == "INSUFFICIENT_DATA"
            assert res["reason_code"] == code
            assert res["missing_inputs"] == missing
            assert res["estimated_sales"] is None and res["inputs"] is None


def test_prediction_failure_is_generic(
    client: TestClient, catalog: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    import kpop_ml.inference as inference

    def boom(*_: object) -> None:
        raise RuntimeError("secret internal detail /srv/models")

    monkeypatch.setattr(inference, "predict", boom)
    r = client.post(URL, json={"album_id": catalog["debut"]})
    assert r.status_code == 500
    err = r.json()["error"]
    assert err["code"] == "PREDICTION_FAILED"
    assert "secret" not in r.text and "/srv" not in r.text


def test_prediction_does_not_write_to_the_database(
    client: TestClient, catalog: dict, session: Session
) -> None:
    def counts() -> tuple[int, int, int]:
        return (
            session.scalar(select(func.count()).select_from(Album)) or 0,
            session.scalar(select(func.count()).select_from(Artist)) or 0,
            session.scalar(select(func.count()).select_from(SalesObservation)) or 0,
        )

    before = counts()
    client.post(URL, json={"album_id": catalog["comeback"]})
    session.expire_all()
    assert counts() == before
