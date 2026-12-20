from hashlib import sha256
from io import BytesIO
from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import detection_api, onnx_detector, vision
from app.main import app, create_app
from app.onnx_detector import ModelSettings, OnnxYolo
from app.vision import DetectionResult, DetectorUnavailable, ImageInput
from app.yolo_boxes import Frame, decode


def png() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (16, 8)).save(buffer, format="PNG")
    return buffer.getvalue()


def upload(data: bytes, mime: str = "image/png"):
    return {"image": ("example", data, mime)}


class EmptyDetector:
    def detect(self, image: ImageInput) -> DetectionResult:
        assert image.pixels.size == (16, 8)
        return DetectionResult(
            detections=[],
            waste_present=None,
            model_version="test",
            model_sha256="0" * 64,
            evidence_type="model_detection",
        )


def test_detection_contract_and_decode_failures(monkeypatch):
    client = TestClient(create_app(EmptyDetector))
    result = client.post("/api/detect", files=upload(png()))
    assert result.status_code == 200
    assert result.json() == {
        "detections": [],
        "waste_present": None,
        "model_version": "test",
        "model_sha256": "0" * 64,
        "evidence_type": "model_detection",
    }
    assert client.post("/api/detect", files=upload(b"invalid")).status_code == 422
    assert client.post("/api/detect", files=upload(png(), "image/jpeg")).status_code == 422
    assert client.post("/api/detect", files=upload(png(), "text/plain")).status_code == 415
    assert client.post("/api/detect", json={}).status_code == 415
    assert client.post("/api/detect", files={"wrong": ("x", png(), "image/png")}).status_code == 422
    monkeypatch.setattr(vision, "MAX_PIXELS", 64)
    assert client.post("/api/detect", files=upload(png())).status_code == 422


def test_size_and_missing_model(monkeypatch, tmp_path):
    client = TestClient(app)
    monkeypatch.setattr(detection_api, "MAX_IMAGE_BYTES", 80)
    assert client.post("/api/detect", files=upload(bytes(81))).status_code == 413
    assert client.post("/api/detect", files=upload(bytes(70_000))).status_code == 413
    monkeypatch.setenv("WASTE_VISION_PATH", str(tmp_path / "missing.onnx"))
    monkeypatch.setenv("WASTE_VISION_DIGEST", "0" * 64)
    monkeypatch.setenv("WASTE_VISION_VERSION", "missing")
    monkeypatch.setenv("WASTE_VISION_LABELS", '["bottle"]')
    monkeypatch.setattr(detection_api, "MAX_IMAGE_BYTES", 1024)
    onnx_detector.configured_detector.cache_clear()
    assert client.post("/api/detect", files=upload(png())).status_code == 503


def raw_output() -> np.ndarray:
    rows = [
        [8, 8, 6, 4, 0.9, 0.1],
        [8, 8, 6, 4, 0.8, 0.1],
        [8, 8, 6, 4, 0.1, 0.7],
        [-10, 8, 6, 4, 0.6, 0.1],
        [8, 8, 6, 4, 0.2, 0.2],
        [8, 8, 6, 4, float("inf"), 0.1],
    ]
    return np.asarray(rows).T[None]


def test_decode():
    boxes = decode(raw_output(), ("plastic", "metal"), Frame(16, 8, 1.0, 0, 4), 0.5)
    assert [d.label for d in boxes] == ["plastic", "metal"]
    assert boxes[0].bbox == (0.3125, 0.25, 0.6875, 0.75)
    assert not decode(raw_output(), ("plastic", "metal"), Frame(16, 8, 1, 0, 4), 1)
    with pytest.raises(DetectorUnavailable, match="dense"):
        decode(np.zeros((1, 7, 10)), ("plastic", "metal"), Frame(16, 8, 1, 0, 4), 0.5)


def test_onnx_wrapper_with_injected_session(tmp_path, monkeypatch):
    class Session:
        fail = False

        def get_inputs(self):
            return [SimpleNamespace(name="input", type="tensor(float)", shape=[1, 3, 32, 32])]

        def get_outputs(self):
            return [SimpleNamespace(name="output")]

        def run(self, names, inputs):
            assert names == ["output"]
            assert inputs["input"].shape == (1, 3, 32, 32)
            assert inputs["input"].dtype == np.float32
            if self.fail:
                raise RuntimeError("runtime failure")
            return [raw_output()]

    path = tmp_path / "local.onnx"
    payload = b"unit fixture"
    path.write_bytes(payload)
    settings = ModelSettings(
        path=path, digest=sha256(payload).hexdigest(), version="test", labels=("plastic", "metal")
    )
    session = Session()
    monkeypatch.setattr(onnx_detector.ort, "InferenceSession", lambda *a, **kw: session)
    detector = OnnxYolo(settings)
    assert detector.detect(vision.decode_image(png(), "image/png")).waste_present
    with pytest.raises(DetectorUnavailable, match="digest"):
        OnnxYolo(settings.model_copy(update={"digest": "0" * 64}))
    with pytest.raises(DetectorUnavailable, match="signature"):
        OnnxYolo(settings.model_copy(update={"labels": ("metal", "metal")}))
    session.fail = True
    with pytest.raises(DetectorUnavailable, match="inference"):
        detector.detect(vision.decode_image(png(), "image/png"))
