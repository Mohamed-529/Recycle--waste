import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageEnhance
from pymongo import MongoClient
from test_sites import auth_header, site_files

from app.main import create_app
from app.site_store import SiteStore


@pytest.fixture
def mongo_app(actors_file):
    uri = os.environ["WASTE_TEST_MONGO_URI"]
    database = f"waste_test_{uuid4().hex[:16]}"
    mongo = MongoClient(uri, serverSelectionTimeoutMS=3000)
    assert mongo.admin.command("hello").get("setName"), "A real replica set is required"
    try:
        with TestClient(create_app(get_store=lambda: SiteStore(uri, database))) as client:
            yield client, mongo[database]
    finally:
        mongo.drop_database(database)
        mongo.close()


@pytest.mark.integration
def test_real_geojson_and_concurrent_duplicate_reports(mongo_app):
    client, database = mongo_app
    data = Path(os.environ["WASTE_VISION_TEST_IMAGE"]).read_bytes()

    def report(key: str, lon: float, actor: str = "a"):
        files = site_files(data, lon=lon)
        files["image"] = ("photo.jpg", data, "image/jpeg")
        return client.post(
            "/api/sites/report",
            headers={
                **auth_header(actor),
                "Idempotency-Key": key,
            },
            files=files,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        result_a = pool.submit(report, "a", -0.00001)
        result_b = pool.submit(report, "b", 0.00001)
        first, second = result_a.result(), result_b.result()
    assert first.status_code == second.status_code == 200, (first.text, second.text)
    assert first.json()["site_id"] == second.json()["site_id"]
    assert {first.json()["disposition"], second.json()["disposition"]} == {"created", "merged"}
    assert report("a", -0.00001).json() == first.json()
    assert report("a", 0.00002).status_code == 409
    assert report("far", 0.02).status_code == 409
    assert database.sites.count_documents({"tenant": "north"}) == 1
    assert database.reports.count_documents({"tenant": "north"}) == 2
    assert any(
        ("location", "2dsphere") in spec["key"] for spec in database.sites.index_information().values()
    )
    response = client.get("/api/sites/nearby?lon=0&lat=0&radius_m=30", headers=auth_header("a"))
    assert response.json()["features"][0]["geometry"]["coordinates"] == [0, 0]
    assert client.get("/api/sites/nearby?lon=0&lat=0", headers=auth_header("b")).json()["features"] == []
    assert (
        client.get("/api/sites/nearby?lon=1&lat=1&radius_m=30", headers=auth_header("a")).json()["features"]
        == []
    )


@pytest.mark.integration
def test_nearby_distinct_image_requires_review(mongo_app):
    client, database = mongo_app
    photo = Path(os.environ["WASTE_VISION_TEST_IMAGE"]).read_bytes()
    buffer = BytesIO()
    with Image.open(BytesIO(photo)) as image:
        ImageEnhance.Brightness(image).enhance(0.85).convert("RGB").save(buffer, format="JPEG")
    for key, contents in (("first", photo), ("second", buffer.getvalue())):
        files = site_files(contents)
        files["image"] = ("litter.jpg", contents, "image/jpeg")
        response = client.post(
            "/api/sites/report",
            files=files,
            headers={
                **auth_header("a"),
                "Idempotency-Key": key,
            },
        )
        assert response.status_code == 200, response.text
    assert response.json()["disposition"] == "needs_review"
    assert database.sites.count_documents({}) == 2
    report = database.reports.find_one({"key": "second"})
    assert report["candidate_similarity"] is not None
    assert report["candidate_likely_match"] is True


@pytest.mark.integration
def test_real_dispatch_permissions_and_revision(mongo_app):
    client, database = mongo_app
    data = Path(os.environ["WASTE_VISION_TEST_IMAGE"]).read_bytes()
    files = site_files(data)
    files["image"] = ("photo.jpg", data, "image/jpeg")
    created = client.post(
        "/api/sites/report",
        files=files,
        headers={
            **auth_header("a"),
            "Idempotency-Key": "report",
        },
    )
    assert created.status_code == 200, created.text
    site = created.json()["site_id"]
    route = f"/api/sites/{site}/status"

    def update(key, state, revision, seed, **values):
        payload = {"status": state, "revision": revision, "reason": "integration test", **values}
        return client.patch(route, headers={**auth_header(seed), "Idempotency-Key": key}, json=payload)

    assert (
        update("skip", "ASSIGNED", 0, "d", collector_id="collector", facility_id="facility").status_code
        == 409
    )
    assert update("triage", "TRIAGED", 0, "d").status_code == 200
    assert (
        update("foreign", "ASSIGNED", 1, "d", collector_id="foreign", facility_id="facility").status_code
        == 422
    )
    assert (
        update("assign", "ASSIGNED", 1, "d", collector_id="collector", facility_id="facility").status_code
        == 200
    )
    assert update("accept", "ACCEPTED", 2, "e").status_code == 403
    assert update("accept", "ACCEPTED", 2, "c").status_code == 200
    assert update("stale", "IN_TRANSIT", 2, "c").status_code == 409
    assert update("accept", "IN_TRANSIT", 3, "c").status_code == 409
    assert update("accept", "ACCEPTED", 2, "c").json()["revision"] == 3

    with ThreadPoolExecutor(max_workers=2) as pool:
        race_a = pool.submit(update, "travel-a", "IN_TRANSIT", 3, "c")
        race_b = pool.submit(update, "travel-b", "IN_TRANSIT", 3, "c")
        assert sorted((race_a.result().status_code, race_b.result().status_code)) == [200, 409]
    assert update("collect", "COLLECTED", 4, "c").status_code == 200
    assert update("deliver", "DELIVERED", 5, "c").status_code == 200
    audit = list(database.workflow_events.find({"site_id": site}).sort("result.revision"))
    assert [item["after"] for item in audit] == [
        "TRIAGED",
        "ASSIGNED",
        "ACCEPTED",
        "IN_TRANSIT",
        "COLLECTED",
        "DELIVERED",
    ]
    assert audit[-1]["actor_id"] == "collector"
    assert client.get(f"/api/sites/{site}/assignment", headers=auth_header("f")).json()["revision"] == 6
    assert client.get(f"/api/sites/{site}/assignment", headers=auth_header("b")).status_code == 404


def real_photo() -> bytes:
    return Path(os.environ["WASTE_VISION_TEST_IMAGE"]).read_bytes()


def adjust_photo(photo: bytes, factor: float) -> bytes:
    buffer = BytesIO()
    with Image.open(BytesIO(photo)) as image:
        ImageEnhance.Brightness(image).enhance(factor).convert("RGB").save(buffer, format="JPEG")
    return buffer.getvalue()


def request_headers(seed: str, key: str):
    return {**auth_header(seed), "Idempotency-Key": key}


def delivered_site(client, photo, *, prefix="site", lon=0.00001):
    files = site_files(photo, lon=lon)
    files["image"] = ("original.jpg", photo, "image/jpeg")
    created = client.post("/api/sites/report", files=files, headers=request_headers("a", prefix + "-report"))
    assert created.status_code == 200, created.text
    route = "/api/sites/" + created.json()["site_id"]
    states = ["TRIAGED", "ASSIGNED", "ACCEPTED", "IN_TRANSIT", "COLLECTED", "DELIVERED"]
    for revision, state in enumerate(states):
        extra = {"collector_id": "collector", "facility_id": "facility"} if state == "ASSIGNED" else {}
        response = client.patch(
            route + "/status",
            headers=request_headers("d" if revision < 2 else "c", f"{prefix}-stage-{revision}"),
            json={
                "revision": revision,
                "status": state,
                "reason": "integration fixture",
                **extra,
            },
        )
        assert response.status_code == 200, response.text
    return route


def submit_cleanup(client, route, photo, *, key="cleanup", lon=0.00001, revision=6):
    files = site_files(photo, lon=lon, revision=revision, captured_at=datetime.now(UTC).isoformat())
    files["image"] = ("after.jpg", photo, "image/jpeg")
    return client.post(route + "/verify-cleanup", headers=request_headers("c", key), files=files)


def decide_recovery(client, route, action, revision, *, key, accepted=True, **checks):
    return client.post(
        route + "/" + action,
        headers=request_headers("v", key),
        json={"revision": revision, "accepted": accepted, "reason": "integration fixture", **checks},
    )


def receive_material(
    client, route, revision, *, key, digest="1" * 64, external="demo-receipt", dataset="demo"
):
    return client.post(
        route + "/receipts",
        headers=request_headers("f", key),
        json={
            "revision": revision,
            "external_id": external,
            "evidence_sha256": digest,
            "material": "plastic",
            "gross_kg": "12.300",
            "tare_kg": "2.100",
            "net_kg": "10.200",
            "measured_at": datetime.now(UTC).isoformat(),
            "acknowledgement": True,
            "dataset": dataset,
        },
    )


@pytest.mark.integration
def test_live_cleanup_receipt_and_replay(mongo_app):
    client, database = mongo_app
    photo = real_photo()
    route = delivered_site(client, photo)
    after = adjust_photo(photo, 0.73)
    assert submit_cleanup(client, route, photo, key="reused").status_code == 409
    assert submit_cleanup(client, route, after, lon=1, key="too-far").status_code == 422
    assert receive_material(client, route, 6, key="premature").status_code == 409
    assert submit_cleanup(client, route, after).status_code == 200
    bundle = client.get(route + "/verification", headers=auth_header("v")).json()
    assert bundle["cleanup"]["evidence_state"] == "pending_review"
    assert (
        client.get(route + "/verification/after", headers=auth_header("v")).headers["Cache-Control"]
        == "no-store"
    )
    assert (
        decide_recovery(
            client, route, "cleanup/review", 7, key="wrong-scene", same_scene=False, waste_reduced=True
        ).status_code
        == 422
    )
    assert (
        decide_recovery(
            client, route, "cleanup/review", 7, key="checked", same_scene=True, waste_reduced=True
        ).status_code
        == 200
    )
    assert receive_material(client, route, 8, key="receipt").status_code == 200
    assert decide_recovery(client, route, "complete", 9, key="early-complete").status_code == 409
    accepted = decide_recovery(client, route, "receipts/review", 9, key="receipt-review")
    assert accepted.json()["status"] == "RECEIPT_VERIFIED"
    assert (
        decide_recovery(client, route, "receipts/review", 9, key="receipt-review").json() == accepted.json()
    )
    assert decide_recovery(client, route, "complete", 10, key="complete").json()["status"] == "VERIFIED"
    assert database.receipts.count_documents({"receipt_state": "verified", "net_g": 10200}) == 1
    assert database.cleanups.count_documents({}) == 1

    second = delivered_site(client, adjust_photo(photo, 0.90), prefix="other", lon=0.001)
    assert submit_cleanup(client, second, after, key="other-reuse", lon=0.001).status_code == 409
    assert (
        submit_cleanup(client, second, adjust_photo(photo, 0.52), key="other-cleanup", lon=0.001).status_code
        == 200
    )
    assert (
        decide_recovery(
            client, second, "cleanup/review", 7, key="other-review", same_scene=True, waste_reduced=True
        ).status_code
        == 200
    )
    assert receive_material(client, second, 8, key="copied-receipt", external="new-id").status_code == 409
    assert receive_material(client, second, 8, key="copied-id", digest="2" * 64).status_code == 409
    assert database.receipt_digests.count_documents({}) == 1


@pytest.mark.integration
def test_real_impact_excludes_open_duplicate_and_other_tenant_receipts(mongo_app):
    client, database = mongo_app
    photo = real_photo()
    route = delivered_site(client, photo)
    after = adjust_photo(photo, 0.71)
    assert submit_cleanup(client, route, after).status_code == 200
    assert (
        decide_recovery(
            client, route, "cleanup/review", 7, key="cleanup-review", same_scene=True, waste_reduced=True
        ).status_code
        == 200
    )
    assert receive_material(client, route, 8, key="receipt").status_code == 200
    assert decide_recovery(client, route, "receipts/review", 9, key="review").status_code == 200
    now = datetime.now(UTC)
    params = {
        "start": (now - timedelta(days=1)).isoformat(),
        "end": (now + timedelta(days=1)).isoformat(),
        "dataset": "demo",
    }
    summary = "/api/impact/summary"
    assert client.get(summary, params=params, headers=auth_header("d")).json()["verified_receipts"] == 0
    done = decide_recovery(client, route, "complete", 10, key="complete")
    assert done.status_code == 200, done.text
    assert decide_recovery(client, route, "complete", 10, key="complete").json() == done.json()
    final = client.get(summary, params=params, headers=auth_header("d"))
    assert final.status_code == 200, final.text
    assert final.json()["verified_receipts"] == 1
    assert final.json()["measured_diverted_kg"] == "10.200"
    assert final.json()["modeled_kg_co2e"] is None
    assert (
        client.get(summary, params={**params, "dataset": "operational"}, headers=auth_header("d")).json()[
            "verified_receipts"
        ]
        == 0
    )
    assert client.get(summary, params=params, headers=auth_header("b")).status_code == 403
    assert database.receipts.count_documents({"receipt_state": "verified"}) == 1
