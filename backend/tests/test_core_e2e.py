"""Real model, real replica set, test-only identities and receipts."""

from datetime import UTC, datetime, timedelta

import pytest
from test_sites import auth_header, site_files
from test_sites_integration import (
    adjust_photo,
    decide_recovery,
    real_photo,
    receive_material,
    request_headers,
    submit_cleanup,
)
from test_sites_integration import mongo_app as mongo_app


@pytest.mark.integration
def test_e2e_merge_through_impact_with_atomic_rollback(mongo_app):
    client, database = mongo_app
    photo = real_photo()
    reports = []
    for key, longitude in (("e2e-first", -0.00001), ("e2e-duplicate", 0.00001)):
        files = site_files(photo, lon=longitude)
        files["image"] = ("capture.jpg", photo, "image/jpeg")
        response = client.post("/api/sites/report", files=files, headers=request_headers("a", key))
        assert response.status_code == 200, response.text
        reports.append(response.json())

    site = reports[0]["site_id"]
    assert reports[1]["site_id"] == site
    assert [report["disposition"] for report in reports] == ["created", "merged"]
    assert database.reports.count_documents({"result.site_id": site}) == 2
    root = f"/api/sites/{site}"

    # Force the audit insert to fail after the site update inside the real Mongo transaction.
    database.create_collection("workflow_events", validator={"reason": {"$ne": "forced storage failure"}})
    payload = {"revision": 0, "status": "TRIAGED", "reason": "forced storage failure"}
    headers = request_headers("d", "retryable-triage")
    assert client.patch(root + "/status", json=payload, headers=headers).status_code == 503
    record = database.sites.find_one({"_id": site})
    assert (record["revision"], record["status"]) == (0, "REPORTED")
    assert database.workflow_events.count_documents({}) == 0

    database.command("collMod", "workflow_events", validator={})
    retry = client.patch(root + "/status", json=payload, headers=headers)
    assert retry.status_code == 200, retry.text
    assert client.patch(root + "/status", json=payload, headers=headers).json() == retry.json()
    assert database.workflow_events.count_documents({}) == 1

    for revision, state in enumerate(["ASSIGNED", "ACCEPTED", "IN_TRANSIT", "COLLECTED", "DELIVERED"], 1):
        assign = {"collector_id": "collector", "facility_id": "facility"} if revision == 1 else {}
        changed = client.patch(
            root + "/status",
            headers=request_headers("d" if revision == 1 else "c", f"e2e-stage-{revision}"),
            json={
                "revision": revision,
                "status": state,
                "reason": "integration fixture",
                **assign,
            },
        )
        assert changed.status_code == 200, changed.text

    assignment = root + "/assignment"
    assert client.get(assignment, headers=auth_header("e")).status_code == 404
    assert client.get(assignment, headers=auth_header("b")).status_code == 404
    assert client.get(assignment, headers=auth_header("c")).headers["Cache-Control"] == "no-store"
    after = adjust_photo(photo, 0.67)
    assert submit_cleanup(client, root, after, key="e2e-cleanup").status_code == 200
    assert (
        decide_recovery(
            client, root, "cleanup/review", 7, key="e2e-review-cleanup", same_scene=True, waste_reduced=True
        ).status_code
        == 200
    )
    assert receive_material(client, root, 8, key="e2e-receipt").status_code == 200
    assert decide_recovery(client, root, "receipts/review", 9, key="e2e-receipt-review").status_code == 200
    assert decide_recovery(client, root, "complete", 10, key="e2e-closure").status_code == 200

    now = datetime.now(UTC)
    result = client.get(
        "/api/impact/summary",
        headers=auth_header("d"),
        params={
            "start": (now - timedelta(days=1)).isoformat(),
            "end": (now + timedelta(days=1)).isoformat(),
            "dataset": "demo",
        },
    )
    assert result.status_code == 200, result.text
    assert (result.json()["verified_receipts"], result.json()["measured_diverted_kg"]) == (1, "10.200")
    assert database.workflow_events.count_documents({"site_id": site}) == 11
