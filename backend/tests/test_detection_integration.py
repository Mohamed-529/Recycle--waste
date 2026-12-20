"""Integration requires a reviewed model and a locally supplied positive fixture."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.integration
def test_real_waste_model():
    fixture = Path(os.environ["WASTE_VISION_TEST_IMAGE"])
    expected_label = os.environ["WASTE_VISION_TEST_LABEL"]
    mime = os.environ.get("WASTE_VISION_TEST_MIME", "image/jpeg")
    result = TestClient(app).post("/api/detect", files={"image": (fixture.name, fixture.read_bytes(), mime)})
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["evidence_type"] == "model_detection"
    assert body["waste_present"] is True
    assert body["model_version"] == os.environ["WASTE_VISION_VERSION"]
    assert body["model_sha256"] == os.environ["WASTE_VISION_DIGEST"].lower()
    assert expected_label in {detection["label"] for detection in body["detections"]}


@pytest.mark.integration
def test_material_endpoint_runs_the_configured_model():
    fixture = Path(os.environ["WASTE_VISION_TEST_IMAGE"])
    mime = os.environ.get("WASTE_VISION_TEST_MIME", "image/jpeg")
    result = TestClient(app).post(
        "/api/materials/assess?locality=unconfigured-smoke",
        files={"image": (fixture.name, fixture.read_bytes(), mime)},
    )
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["recyclable"] is None
    assert body["measured_weight_kg"] is None
    assert body["evidence"]["waste_present"] is True
