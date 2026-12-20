from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from bson.decimal128 import Decimal128
from fastapi.testclient import TestClient
from pydantic import ValidationError
from pymongo.errors import ConnectionFailure
from test_detection import EmptyDetector
from test_sites import auth_header

from app.actors import Actor
from app.impact import Factor, FactorsUnavailable, Window, load_factors, summarize
from app.impact_api import pipeline
from app.main import create_app

JAN = datetime(2026, 1, 1, tzinfo=UTC)
FEB = datetime(2026, 2, 1, tzinfo=UTC)


def example_factor(**changes):
    return Factor.model_validate(
        {
            "tenant": "north",
            "material": "metal",
            "region": "Test region",
            "source": "https://example.org/factor",
            "version": "unit-fixture",
            "baseline": "Baseline process",
            "alternative": "Alternative process",
            "effective_from": "2026-01-01",
            "effective_until": "2026-12-31",
            "unit": "kgCO2e/kg",
            "avoided": "0.12505",
            "low": "0.10",
            "high": "0.15",
            **changes,
        }
    )


def test_totals_use_exact_units_and_provenance():
    window = Window(start=JAN, end=FEB)
    metal = ("metal", Decimal("8000"), 2)
    plastic = ("plastic", Decimal("1001"), 1)
    factor = example_factor()
    total = summarize([metal], (factor,), "north", window)
    assert total.measured_diverted_kg == Decimal("8.000")
    assert total.verified_receipts == 2
    assert total.modeled_kg_co2e == Decimal("1.000")
    assert total.estimated_volume_m3 is None
    assert total.materials[0].estimate.low_kg_co2e == Decimal("0.800")
    mixed = summarize([metal, plastic], (factor,), "north", window)
    assert mixed.measured_diverted_kg == Decimal("9.001")
    assert mixed.modeled_kg_co2e is None
    assert mixed.materials[1].estimate is None
    assert summarize([], (), "north", window).verified_receipts == 0
    assert summarize([metal], (factor, factor), "north", window).modeled_kg_co2e is None
    assert (
        summarize([metal], (example_factor(effective_from="2026-01-02"),), "north", window).modeled_kg_co2e
        is None
    )
    with pytest.raises(ValidationError):
        example_factor(low="3")
    with pytest.raises(ValidationError):
        Window(start=FEB, end=JAN)


def test_scope_bounds_and_query_shape(actors_file):
    actor = Actor(id="d", tenant="north", role="dispatcher")
    rows = [{"_id": "metal", "grams": Decimal128("8000"), "count": 2}]
    cursor = SimpleNamespace(to_list=AsyncMock(return_value=rows))

    def aggregate(stages, **options):
        assert stages[0]["$match"]["tenant"] == actor.tenant
        assert stages[0]["$match"]["dataset"] == "demo"
        assert stages[0]["$match"]["receipt_state"] == "verified"
        assert options["maxTimeMS"] == 3000
        return cursor

    receipts = SimpleNamespace(aggregate=aggregate)
    store = SimpleNamespace(
        client=SimpleNamespace(close=lambda: None),
        db=SimpleNamespace(receipts=receipts),
        initialize=AsyncMock(),
    )
    assert pipeline("north", Window(start=JAN, end=FEB))[0]["$match"]["dataset"]["$in"] == [
        "operational",
        None,
    ]
    with TestClient(create_app(EmptyDetector, lambda: store)) as client:
        url = "/api/impact/summary"
        params = {"start": JAN.isoformat(), "end": FEB.isoformat(), "dataset": "demo"}
        result = client.get(url, params=params, headers=auth_header("d"))
        assert result.json()["measured_diverted_kg"] == "8.000"
        assert result.json()["window"]["dataset"] == "demo"
        assert client.get(url, params=params, headers=auth_header("a")).status_code == 403
        assert client.get(url, headers=auth_header("d")).status_code == 422
        assert (
            client.get(url, params={**params, "end": JAN.isoformat()}, headers=auth_header("d")).status_code
            == 422
        )
        cursor.to_list.side_effect = ConnectionFailure()
        assert client.get(url, params=params, headers=auth_header("d")).status_code == 503


def test_loading_factor_file(tmp_path, monkeypatch):
    path = tmp_path / "factors.json"
    load_factors.cache_clear()
    monkeypatch.delenv("WASTE_IMPACT_FACTORS_PATH", raising=False)
    assert load_factors() == ()
    monkeypatch.setenv("WASTE_IMPACT_FACTORS_PATH", str(path))
    for invalid in ("invalid", " " * (1024 * 1024 + 1)):
        load_factors.cache_clear()
        path.write_text(invalid)
        with pytest.raises(FactorsUnavailable):
            load_factors()
    path.write_text(f"[{example_factor().model_dump_json()}]")
    assert load_factors()[0].region == "Test region"
    load_factors.cache_clear()
