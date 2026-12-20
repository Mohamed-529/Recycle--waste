"""Read-only evidence views for scoped recovery reviewers."""

from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel
from pymongo.errors import PyMongoError

from .actors import require_role
from .cleanup import CleanupSummary
from .receipts import RecoveryMaterial
from .recovery_api import Scope, SiteId, Storage
from .recovery_store import read_receipt
from .site_store import Document

router = APIRouter(prefix="/api/sites")


class ReceiptView(BaseModel):
    external_id: str
    facility_id: str
    material: RecoveryMaterial
    gross_g: int
    tare_g: int
    net_g: int
    receipt_state: str
    evidence_sha256: str


class ReviewBundle(BaseModel):
    cleanup: CleanupSummary | None
    receipt: ReceiptView | None


async def scoped_site(site_id: SiteId, actor: Scope, store: Storage) -> Document:
    require_role(actor, "dispatcher", "verifier")
    site = await store.db.sites.find_one({"_id": site_id, "tenant": actor.tenant})
    if site is None:
        raise HTTPException(404, "Site not found")
    return site


@router.get("/{site_id}/verification", response_model=ReviewBundle)
async def review_bundle(site_id: SiteId, actor: Scope, store: Storage, response: Response) -> ReviewBundle:
    try:
        site = await scoped_site(site_id, actor, store)
        cleanup = await store.db.cleanups.find_one({"_id": site.get("cleanup_id"), "tenant": actor.tenant})
        receipt = await read_receipt(store, site)
    except PyMongoError as error:
        raise HTTPException(503, "Evidence storage unavailable") from error
    summary = (
        CleanupSummary.model_validate(
            {
                **cleanup["summary"],
                "evidence_state": site["cleanup_state"],
            }
        )
        if cleanup
        else None
    )
    response.headers["Cache-Control"] = "no-store"
    return ReviewBundle(cleanup=summary, receipt=ReceiptView.model_validate(receipt) if receipt else None)


@router.get("/{site_id}/verification/{side}")
async def image(site_id: SiteId, side: Literal["before", "after"], actor: Scope, store: Storage) -> Response:
    try:
        site = await scoped_site(site_id, actor, store)
        cleanup = await store.db.cleanups.find_one({"_id": site.get("cleanup_id"), "tenant": actor.tenant})
        evidence = (
            await store.db.reports.find_one({"_id": cleanup["before_id"], "tenant": actor.tenant})
            if cleanup and side == "before"
            else cleanup
        )
    except PyMongoError as error:
        raise HTTPException(503, "Evidence storage unavailable") from error
    if not evidence:
        raise HTTPException(404, "Cleanup evidence is unavailable")
    return Response(
        evidence["evidence"]["preview_jpeg"], media_type="image/jpeg", headers={"Cache-Control": "no-store"}
    )
