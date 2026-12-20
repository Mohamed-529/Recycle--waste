import json
from hashlib import sha256
from types import SimpleNamespace

from fastapi.testclient import TestClient
from pymongo.errors import ConnectionFailure
from test_detection import EmptyDetector, png

from app.actors import Actor, credentials
from app.main import create_app
from app.site_models import Features, Point, ReportResult, prepare_evidence
from app.site_store import SiteConflict, candidate_query, configured_store, masked_point
from app.vision import DetectorUnavailable, decode_image


def auth_header(seed: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {seed * 32}"}


def site_files(data: bytes, lon: float = 0.00001, **changes):
    metadata = {
        "location": {"type": "Point", "coordinates": [lon, 0.00001]},
        "accuracy_m": 5,
        "consent": True,
        "evidence_sha256": sha256(data).hexdigest(),
        **changes,
    }
    return {"image": ("a.png", data, "image/png"), "metadata": (None, json.dumps(metadata))}


class SiteDouble:
    error = None
    client = SimpleNamespace(close=lambda: None)

    async def report(self, actor, key, request, evidence):
        assert actor.tenant == "north"
        assert key == "sample"
        assert request.location.coordinates == (0.00001, 0.00001)
        assert evidence.preview_jpeg.startswith(bytes.fromhex("ffd8"))
        if self.error:
            raise self.error
        return ReportResult(report_id="r", site_id="s", disposition="needs_review")

    async def nearby(self, actor, point, radius, limit):
        if self.error:
            raise self.error
        assert (radius, limit) == (1000, 50)
        return Features(features=[])


def test_site_routes(actors_file):
    store = SiteDouble()
    headers = {**auth_header("a"), "Idempotency-Key": "sample"}
    path = "/api/sites/report"
    with TestClient(create_app(EmptyDetector, lambda: store)) as client:
        assert client.post(path, files=site_files(png())).status_code == 401
        assert (
            client.post(path, headers={**headers, **auth_header("c")}, files=site_files(png())).status_code
            == 401
        )
        assert (
            client.post(path, headers={**headers, **auth_header("d")}, files=site_files(png())).status_code
            == 403
        )
        assert client.post(path, headers=headers, files=site_files(png(), lon=181)).status_code == 422
        assert client.post(path, headers=headers, files=site_files(png(), consent=False)).status_code == 422
        assert (
            client.post(path, headers=headers, files=site_files(png(), evidence_sha256="0" * 64)).status_code
            == 422
        )
        assert (
            client.post(path, headers=headers, files={"image": ("x.png", png(), "image/png")}).status_code
            == 422
        )
        assert client.post(path, headers=headers, files=site_files(b"incorrect")).status_code == 422
        assert client.post(path, headers=headers, files=site_files(png())).json()["site_id"] == "s"
        nearby = "/api/sites/nearby?lon=0&lat=0"
        assert client.get(nearby, headers=headers).json() == {"type": "FeatureCollection", "features": []}
        assert client.get(nearby + "&limit=101", headers=headers).status_code == 422
        store.error = SiteConflict("collision")
        assert client.post(path, headers=headers, files=site_files(png())).status_code == 409
        store.error = ConnectionFailure()
        assert client.post(path, headers=headers, files=site_files(png())).status_code == 503
        assert client.get(nearby, headers=headers).status_code == 503


def test_unavailable_dependencies_and_invalid_credentials(actors_file, monkeypatch):
    monkeypatch.delenv("WASTE_MONGO_URI", raising=False)
    assert configured_store() is None
    headers = auth_header("a")
    nearby = "/api/sites/nearby?lon=0&lat=0"
    with TestClient(create_app(EmptyDetector)) as client:
        assert client.get(nearby, headers=headers).status_code == 503
        for data in ("invalid json", " " * (1024 * 1024 + 1)):
            actors_file.write_text(data)
            credentials.cache_clear()
            assert client.get(nearby, headers=headers).status_code == 503
        monkeypatch.delenv("WASTE_CREDENTIALS_PATH", raising=False)
        credentials.cache_clear()
        assert client.get(nearby, headers=headers).status_code == 503


def test_detector_failure(actors_file):
    def unavailable():
        raise DetectorUnavailable("fixture")

    with TestClient(create_app(unavailable, SiteDouble)) as client:
        result = client.post(
            "/api/sites/report",
            files=site_files(png()),
            headers={
                **auth_header("a"),
                "Idempotency-Key": "sample",
            },
        )
        assert result.status_code == 503


def test_geojson_mask_and_evidence():
    actor = Actor(id="r", tenant="north", role="reporter")
    point = Point(coordinates=(12.123456, 0.123456))
    query = candidate_query(actor.tenant, point, 30)
    assert query["location"]["$geoWithin"]["$centerSphere"][0] == [12.123456, 0.123456]
    assert masked_point(point.model_dump()).coordinates != point.coordinates
    decoded = decode_image(png(), "image/png")
    evidence = prepare_evidence(decoded, EmptyDetector().detect(decoded))
    assert evidence.descriptor == []
    assert len(evidence.sha256) == 64
