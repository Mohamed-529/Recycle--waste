from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from pymongo.errors import ConnectionFailure
from test_detection import EmptyDetector, png
from test_sites import auth_header, site_files

from app import recovery_api
from app.actors import Actor
from app.cleanup import CleanupReview, CleanupUpload, Review, cleanup_summary, validate_cleanup
from app.main import create_app
from app.receipts import FacilityReceipt, complete_recovery, receipt_record, review_receipt
from app.recovery_store import record_review, stage_cleanup, stage_receipt
from app.site_models import PreparedEvidence
from app.vision import Detection, DetectionResult, DetectorUnavailable
from app.workflow import WorkflowError, WorkflowResult

NOW = datetime.now(UTC)
COLLECTOR, FACILITY, REVIEWER = (
    Actor(id=identity, tenant="north", role=role)
    for identity, role in (("collector", "collector"), ("facility", "recycler"), ("verifier", "verifier"))
)
SITE = {
    "_id": "site",
    "tenant": "north",
    "anchor": "anchor",
    "collector_id": "collector",
    "facility_id": "facility",
    "status": "DELIVERED",
    "revision": 6,
    "created_at": NOW - timedelta(hours=1),
    "location": {"type": "Point", "coordinates": [0, 0]},
    "cleanup_state": "approved",
}


def upload_model(**changes):
    return CleanupUpload.model_validate(
        {
            "location": SITE["location"],
            "accuracy_m": 7,
            "consent": True,
            "evidence_sha256": "a" * 64,
            "revision": 6,
            "captured_at": NOW,
            **changes,
        }
    )


def receipt_json(**changes):
    return {
        "revision": 6,
        "external_id": "weigh-01",
        "evidence_sha256": "b" * 64,
        "measured_at": NOW.isoformat(),
        "material": "plastic",
        "gross_kg": "12.345",
        "tare_kg": "2.345",
        "net_kg": "10.000",
        "acknowledgement": True,
        **changes,
    }


def evidence(digest, count, vector=(0.6, 0.8)):
    boxes = [Detection(label="litter", confidence=0.8, bbox=(0, 0, 1, 1)) for _ in range(count)]
    return PreparedEvidence(
        sha256=digest,
        descriptor=list(vector),
        preview_jpeg=b"test",
        detection=DetectionResult(
            detections=boxes,
            waste_present=bool(boxes),
            model_version="unit",
            model_sha256="0" * 64,
            evidence_type="model_detection",
        ),
    )


def test_cleanup_guards_and_hints():
    site = {**SITE, "cleanup_state": None}
    validate_cleanup(site, COLLECTOR, upload_model(), NOW)
    for target, actor, data, status in (
        (site, REVIEWER, upload_model(), 403),
        (SITE, COLLECTOR, upload_model(), 409),
        (site, COLLECTOR, upload_model(location={"coordinates": [1, 1]}), 422),
        (site, COLLECTOR, upload_model(captured_at=NOW + timedelta(minutes=10)), 422),
    ):
        with pytest.raises(WorkflowError) as raised:
            validate_cleanup(target, actor, data, NOW)
        assert raised.value.status == status
    before, after = evidence("before", 2), evidence("after", 1)
    assert cleanup_summary("site", before, after).model_hint == "possible_reduction"
    assert cleanup_summary("site", before, evidence("x", 0)).model_hint == "uncertain_reduction"
    assert cleanup_summary("site", before, evidence("x", 1, (0, -1))).model_hint == "uncertain_scene"
    with pytest.raises(WorkflowError, match="repeats"):
        cleanup_summary("site", before, before)


def test_receipt_schema_and_guards():
    receipt = FacilityReceipt.model_validate(receipt_json())
    assert receipt_record(SITE, FACILITY, receipt, NOW)["net_g"] == 10_000
    for values in ({"net_kg": "11"}, {"net_kg": "-1"}, {"acknowledgement": False}, {"net_kg": "10.0001"}):
        with pytest.raises(ValidationError):
            FacilityReceipt.model_validate(receipt_json(**values))
    for site, actor, payload, expected in (
        (SITE, COLLECTOR, receipt, 403),
        ({**SITE, "cleanup_state": None}, FACILITY, receipt, 409),
        (SITE, FACILITY, receipt.model_copy(update={"measured_at": NOW - timedelta(days=2)}), 422),
    ):
        with pytest.raises(WorkflowError) as rejected:
            receipt_record(site, actor, payload, NOW)
        assert rejected.value.status == expected
    review = Review(revision=6, accepted=True, reason="test")
    with pytest.raises(WorkflowError, match="pending"):
        review_receipt(SITE, None, review)
    with pytest.raises(WorkflowError, match="verified"):
        complete_recovery(SITE, None, review)
    with pytest.raises(WorkflowError, match="explicitly"):
        complete_recovery(SITE, None, review.model_copy(update={"accepted": False}))


@pytest.mark.asyncio
async def test_recovery_storage_actions():
    before, after = evidence("anchor", 2), evidence("after", 1)
    reports = SimpleNamespace(
        find_one=AsyncMock(
            side_effect=[
                None,
                {"_id": "r", "evidence": before.model_dump()},
                None,
                {"_id": "r", "evidence": before.model_dump()},
                {"_id": "duplicate"},
            ]
        )
    )
    cleanups = SimpleNamespace(insert_one=AsyncMock())
    receipts = SimpleNamespace(insert_one=AsyncMock(), find_one=AsyncMock(), update_one=AsyncMock())
    store = SimpleNamespace(
        db=SimpleNamespace(
            reports=reports,
            cleanups=cleanups,
            receipts=receipts,
            receipt_digests=SimpleNamespace(insert_one=AsyncMock()),
        )
    )
    site = {**SITE, "cleanup_state": None}
    with pytest.raises(WorkflowError, match="Before"):
        await stage_cleanup(store, site, COLLECTOR, upload_model(), after, None)
    assert (await stage_cleanup(store, site, COLLECTOR, upload_model(), after, None))[
        "cleanup_state"
    ] == "pending_review"
    with pytest.raises(WorkflowError, match="repeats"):
        await stage_cleanup(store, site, COLLECTOR, upload_model(), after, None)
    cleanup = CleanupReview(revision=6, reason="review", accepted=True, same_scene=False, waste_reduced=True)
    pending = {**SITE, "cleanup_state": "pending_review"}
    with pytest.raises(WorkflowError, match="confirm"):
        await record_review(store, pending, REVIEWER, cleanup, "cleanup", None)
    with pytest.raises(WorkflowError, match="pending"):
        await record_review(store, SITE, REVIEWER, cleanup, "cleanup", None)
    with pytest.raises(WorkflowError, match="independent"):
        await record_review(store, pending, COLLECTOR, cleanup, "cleanup", None)
    assert (
        await record_review(
            store, pending, REVIEWER, cleanup.model_copy(update={"accepted": False}), "cleanup", None
        )
    )["cleanup_state"] == "rejected"
    assert (
        await record_review(
            store, pending, REVIEWER, cleanup.model_copy(update={"same_scene": True}), "cleanup", None
        )
    )["cleanup_state"] == "approved"
    receipt_key = (
        await stage_receipt(store, SITE, FACILITY, FacilityReceipt.model_validate(receipt_json()), None)
    )["receipt_id"]
    receipt = receipts.insert_one.call_args.args[0]
    review = Review(revision=6, reason="review", accepted=True)
    with pytest.raises(WorkflowError, match="pending"):
        await record_review(store, SITE, REVIEWER, review, "receipt", None)
    receipts.find_one.return_value = receipt
    attached = {**SITE, "receipt_id": receipt_key}
    assert (await record_review(store, attached, REVIEWER, review, "receipt", None))[
        "status"
    ] == "RECEIPT_VERIFIED"
    assert (
        await record_review(
            store, attached, REVIEWER, review.model_copy(update={"accepted": False}), "receipt", None
        )
    )["receipt_id"] is None
    receipts.find_one.return_value = {**receipt, "receipt_state": "verified"}
    assert (
        await record_review(
            store, {**attached, "status": "RECEIPT_VERIFIED"}, REVIEWER, review, "complete", None
        )
    )["status"] == "VERIFIED"


def test_recovery_http_and_private_views(actors_file, monkeypatch):
    present = {**SITE, "cleanup_id": "c", "cleanup_state": "pending_review", "receipt_id": "credit"}
    before = evidence("before", 2)
    after = evidence("after", 1)
    cleanup = {
        "before_id": "r",
        "evidence": after.model_dump(),
        "summary": cleanup_summary("site", before, after).model_dump(),
    }
    database = SimpleNamespace(
        sites=SimpleNamespace(find_one=AsyncMock(return_value=present)),
        cleanups=SimpleNamespace(find_one=AsyncMock(return_value=cleanup)),
        reports=SimpleNamespace(find_one=AsyncMock(return_value={"evidence": before.model_dump()})),
        receipts=SimpleNamespace(
            find_one=AsyncMock(
                return_value=receipt_record(
                    SITE, FACILITY, FacilityReceipt.model_validate(receipt_json()), NOW
                )
            )
        ),
    )
    fake = SimpleNamespace(db=database, client=SimpleNamespace(close=lambda: None))

    async def mutate(store, actor, site_id, key, name, revision, payload, reason, apply):
        if key == "conflict":
            raise WorkflowError(409, "replay")
        if key == "unavailable":
            raise ConnectionFailure()
        return WorkflowResult(
            site_id=site_id,
            status="DELIVERED",
            revision=revision + 1,
            collector_id="collector",
            facility_id="facility",
        )

    monkeypatch.setattr(recovery_api, "mutate_site", mutate)

    def headers(seed, key="key"):
        return {**auth_header(seed), "Idempotency-Key": key}

    route = "/api/sites/site"
    with TestClient(create_app(EmptyDetector, lambda: fake)) as client:
        files = site_files(png(), revision=6, captured_at=NOW.isoformat())
        assert client.post(route + "/verify-cleanup", headers=headers("c"), files=files).status_code == 200
        bad = site_files(png(), revision=6, captured_at=NOW.isoformat(), evidence_sha256="0" * 64)
        assert client.post(route + "/verify-cleanup", headers=headers("c"), files=bad).status_code == 422
        corrupt = site_files(b"wrong", revision=6, captured_at=NOW.isoformat())
        assert client.post(route + "/verify-cleanup", headers=headers("c"), files=corrupt).status_code == 422
        assert client.post(route + "/receipts", headers=headers("f"), json=receipt_json()).status_code == 200
        assert client.post(route + "/receipts", headers=headers("c"), json=receipt_json()).status_code == 403
        data = {"revision": 6, "accepted": True, "reason": "test"}
        assert (
            client.post(
                route + "/cleanup/review",
                headers=headers("v"),
                json={**data, "same_scene": True, "waste_reduced": True},
            ).status_code
            == 200
        )
        assert (
            client.post(route + "/receipts/review", headers=headers("v", "conflict"), json=data).status_code
            == 409
        )
        assert (
            client.post(route + "/complete", headers=headers("v", "unavailable"), json=data).status_code
            == 503
        )
        assert client.get(route + "/verification", headers=headers("c")).status_code == 403
        assert client.get(route + "/verification", headers=headers("v")).json()["receipt"]["net_g"] == 10000
        for side in ("before", "after"):
            result = client.get(route + "/verification/" + side, headers=headers("v"))
            assert result.headers["Cache-Control"] == "no-store"
        database.sites.find_one.return_value = None
        assert client.get(route + "/verification", headers=headers("v")).status_code == 404
        database.sites.find_one.side_effect = ConnectionFailure()
        assert client.get(route + "/verification", headers=headers("v")).status_code == 503
        assert client.get(route + "/verification/after", headers=headers("v")).status_code == 503

    def no_model():
        raise DetectorUnavailable("fixture")

    with TestClient(create_app(no_model, lambda: fake)) as client:
        assert client.post(route + "/verify-cleanup", headers=headers("c"), files=files).status_code == 503
