from datetime import date

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from test_detection import EmptyDetector, png, upload

from app.main import create_app
from app.material_policy import LocalPolicy, PolicyUnavailable, assess_material, load_policies
from app.vision import Detection, DetectionResult

TODAY = date(2026, 12, 20)


def detections(*labels: str, confidence: float = 0.9) -> DetectionResult:
    return DetectionResult(
        detections=[Detection(label=label, confidence=confidence, bbox=(0, 0, 1, 1)) for label in labels],
        waste_present=True if labels else None,
        model_version="unit-test",
        model_sha256="0" * 64,
        evidence_type="model_detection",
    )


def policy() -> LocalPolicy:
    return LocalPolicy.model_validate(
        {
            "locality": "test-area",
            "version": "v1",
            "source": "Test partner policy",
            "effective_from": "2026-01-01",
            "effective_until": "2026-12-31",
            "rules": {
                "plastic": {"accepted": True, "advice": "Clean bottles only."},
                "paper": {"accepted": False, "advice": "Use a different facility."},
            },
        }
    )


@pytest.mark.parametrize(
    ("labels", "condition", "reason", "recyclable"),
    [
        (("plastic_bottle",), "clean", "local_rule", True),
        (("paper",), "clean", "local_rule", False),
        (("plastic_bottle",), "unknown", "condition_unconfirmed", None),
        (("plastic_bottle",), "contaminated", "contamination_review", None),
        (("litter",), "clean", "uncertain_material", None),
        ((), "clean", "uncertain_material", None),
        (("plastic_bottle", "glass"), "clean", "mixed_or_conflicting", None),
        (("plastic_bottle", "battery"), "clean", "hazard_review", None),
        (("drinks_can",), "clean", "missing_local_rule", None),
    ],
)
def test_acceptance_paths(labels, condition, reason, recyclable):
    result = assess_material(detections(*labels), "test-area", condition, policy(), TODAY)
    assert (result.reason, result.recyclable) == (reason, recyclable)
    assert result.measured_weight_kg is None
    assert (result.policy_version, result.policy_source) == ("v1", "Test partner policy")


def test_expired_and_low_confidence():
    expired = assess_material(detections("plastic"), "test-area", "clean", policy(), date(2027, 1, 1))
    assert expired.recyclable is None
    assert expired.policy_version is None
    weak = assess_material(detections("plastic", confidence=0.3), "test-area", "clean", policy(), TODAY)
    assert weak.reason == "uncertain_material"
    with pytest.raises(ValidationError):
        LocalPolicy.model_validate({**policy().model_dump(), "effective_until": date(2025, 1, 1)})


def test_config_and_route(monkeypatch, tmp_path):
    client = TestClient(create_app(EmptyDetector))
    load_policies.cache_clear()
    monkeypatch.delenv("WASTE_POLICY_PATH", raising=False)
    url = "/api/materials/assess?locality=test-area"
    result = client.post(url, files=upload(png()))
    assert result.status_code == 200
    assert result.json()["reason"] == "uncertain_material"
    assert client.post("/api/materials/assess", files=upload(png())).status_code == 422
    file = tmp_path / "policies.json"
    monkeypatch.setenv("WASTE_POLICY_PATH", str(file))
    load_policies.cache_clear()
    assert client.post(url, files=upload(png())).status_code == 503
    text = policy().model_dump_json()
    file.write_text(f"[{text}]")
    assert load_policies()["test-area"].version == "v1"
    for invalid in (f"[{text},{text}]", "no JSON", " " * (1024 * 1024 + 1)):
        load_policies.cache_clear()
        file.write_text(invalid)
        with pytest.raises(PolicyUnavailable):
            load_policies()
    load_policies.cache_clear()
