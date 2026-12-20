"""Cleanup and facility receipts share the audited workflow transaction."""

from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, Literal

from .actors import Actor
from .cleanup import CleanupReview, CleanupUpload, Review, cleanup_review, cleanup_summary, validate_cleanup
from .receipts import FacilityReceipt, complete_recovery, receipt_record, review_receipt
from .site_models import PreparedEvidence
from .site_store import Document, SiteStore
from .workflow import WorkflowError


def independent_reviewer(site: Document, actor: Actor) -> None:
    if actor.role != "verifier" or actor.id in {site.get("collector_id"), site.get("facility_id")}:
        raise WorkflowError(403, "An independent verifier must review this evidence")


async def stage_cleanup(
    store: SiteStore,
    site: Document,
    actor: Actor,
    payload: CleanupUpload,
    after: PreparedEvidence,
    session: Any,
) -> Document:
    validate_cleanup(site, actor, payload, datetime.now(UTC))
    evidence_scope = {"tenant": actor.tenant, "evidence.sha256": site["anchor"]}
    original = await store.db.reports.find_one(evidence_scope, session=session)
    if original is None:
        raise WorkflowError(409, "Before evidence is unavailable; hold for review")
    before = PreparedEvidence.model_validate(original["evidence"])
    summary = cleanup_summary(site["_id"], before, after)
    if await store.db.reports.find_one(
        {"tenant": actor.tenant, "evidence.sha256": after.sha256}, session=session
    ):
        raise WorkflowError(409, "Cleanup evidence repeats a report image")
    identity = sha256(f"{actor.tenant}/{after.sha256}".encode()).hexdigest()
    await store.db.cleanups.insert_one(
        {
            "_id": identity,
            "site_id": site["_id"],
            "tenant": actor.tenant,
            "collector_id": actor.id,
            "captured_at": payload.captured_at,
            "before_id": original["_id"],
            "evidence": after.model_dump(),
            "summary": summary.model_dump(),
        },
        session=session,
    )
    return {"status": site["status"], "cleanup_id": identity, "cleanup_state": "pending_review"}


async def stage_receipt(
    store: SiteStore,
    site: Document,
    actor: Actor,
    payload: FacilityReceipt,
    session: Any,
) -> Document:
    data = receipt_record(site, actor, payload, datetime.now(UTC))
    digest_id = sha256(f"{actor.tenant}/{data['evidence_sha256']}".encode()).hexdigest()
    await store.db.receipt_digests.insert_one({"_id": digest_id, "receipt_id": data["_id"]}, session=session)
    await store.db.receipts.insert_one(data, session=session)
    return {"status": site["status"], "receipt_id": data["_id"]}


async def read_receipt(store: SiteStore, site: Document, session: Any = None) -> Document | None:
    if not site.get("receipt_id"):
        return None
    return await store.db.receipts.find_one(
        {"_id": site["receipt_id"], "tenant": site["tenant"], "site_id": site["_id"]},
        session=session,
    )


async def record_review(
    store: SiteStore,
    site: Document,
    actor: Actor,
    review: Review,
    operation: Literal["cleanup", "receipt", "complete"],
    session: Any,
) -> Document:
    independent_reviewer(site, actor)
    if operation == "cleanup":
        if not isinstance(review, CleanupReview):
            raise WorkflowError(422, "Cleanup review requires scene and waste checks")
        return cleanup_review(site, review)
    receipt = await read_receipt(store, site, session)
    if operation == "complete":
        return complete_recovery(site, receipt, review)
    updates = review_receipt(site, receipt, review)
    if receipt is None:
        raise WorkflowError(409, "No pending receipt")
    await store.db.receipts.update_one(
        {"_id": receipt["_id"], "tenant": actor.tenant},
        {
            "$set": {
                "receipt_state": "verified" if review.accepted else "rejected",
                "reviewed_by": actor.id,
                "reviewed_at": datetime.now(UTC),
            }
        },
        session=session,
    )
    return updates
