from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_discloses_model_not_ready():
    res = client.get("/healthz")
    assert res.status_code == 200
    assert res.json()["vision_model"] == "not_configured"


def test_manual_material_policy():
    data = {"observations": [{"material": "plastic", "confidence": 0.91}]}
    res = client.post("/v1/assess", json=data)
    assert res.status_code == 200
    obj = res.json()
    assert obj["decision"] == "assessed"
    assert obj["recyclable"] is True
    assert obj["model_verified"] is False


def test_conflicting_evidence_requires_review():
    data = {
        "observations": [
            {"material": "plastic", "confidence": 0.82},
            {"material": "glass", "confidence": 0.78},
        ]
    }
    assert client.post("/v1/assess", json=data).json()["decision"] == "needs_review"


def test_contaminated_requires_review():
    data = {"observations": [{"material": "paper", "confidence": 0.99}], "contaminated": True}
    assert client.post("/v1/assess", json=data).json()["recyclable"] is None


def test_ewaste_cannot_be_assigned_generic_recycling():
    data = {"observations": [{"material": "e_waste", "confidence": 0.99}]}
    assert client.post("/v1/assess", json=data).json()["decision"] == "needs_review"


def test_empty_observations_rejected():
    assert client.post("/v1/assess", json={"observations": []}).status_code == 422


def test_claimed_model_source_rejected():
    data = {"observations": [{"material": "plastic", "confidence": 0.99, "source": "yolo"}]}
    assert client.post("/v1/assess", json=data).status_code == 422
