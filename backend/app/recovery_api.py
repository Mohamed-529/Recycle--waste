"""Cleanup, receipt and closure routes."""

from collections.abc import Callable
from hashlib import sha256
from hmac import compare_digest
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Request
from pydantic import ValidationError
from pymongo.errors import PyMongoError
from starlette.concurrency import run_in_threadpool

from .actors import IDENTIFIER, Actor, require_role, signed_in
from .cleanup import CleanupReview, CleanupUpload, Review
from .detection_api import read_upload
from .receipts import FacilityReceipt
from .recovery_store import record_review, stage_cleanup, stage_receipt
from .site_api import SITE_UPLOAD, get_site_store
from .site_models import PreparedEvidence, prepare_evidence
from .site_store import Document, SiteStore
from .vision import Detector, DetectorUnavailable, InvalidImage, decode_image
from .workflow import WorkflowError, WorkflowResult
from .workflow_store import Mutation, mutate_site

SiteId = Annotated[str, Path(pattern=IDENTIFIER)]
Scope = Annotated[Actor, Depends(signed_in)]
Storage = Annotated[SiteStore, Depends(get_site_store)]
Key = Annotated[str, Header(alias="Idempotency-Key", pattern=r"^[a-zA-Z0-9_-]{1,100}$")]


async def change(
    store: SiteStore,
    actor: Actor,
    site_id: str,
    key: str,
    name: str,
    payload: CleanupUpload | FacilityReceipt | Review,
    reason: str,
    apply: Mutation,
) -> WorkflowResult:
    try:
        return await mutate_site(
            store, actor, site_id, key, name, payload.revision, payload.model_dump(mode="json"), reason, apply
        )
    except WorkflowError as error:
        raise HTTPException(error.status, str(error)) from error
    except PyMongoError as error:
        raise HTTPException(503, "Recovery storage is temporarily unavailable") from error


def verification_routes(get_detector: Callable[[], Detector]) -> APIRouter:
    router = APIRouter(prefix="/api/sites")

    @router.post("/{site_id}/verify-cleanup", response_model=WorkflowResult, openapi_extra=SITE_UPLOAD)
    async def upload_cleanup(
        site_id: SiteId,
        request: Request,
        actor: Scope,
        store: Storage,
        key: Key,
    ) -> WorkflowResult:
        require_role(actor, "collector")
        data, mime, metadata = await read_upload(request, report=True)
        try:
            payload = CleanupUpload.model_validate_json(metadata or "")
            if not compare_digest(sha256(data).hexdigest(), payload.evidence_sha256.lower()):
                raise ValueError("Mismatched evidence digest")
        except (ValidationError, ValueError) as error:
            raise HTTPException(422, "Invalid cleanup metadata or image digest") from error

        def analyze() -> PreparedEvidence:
            image = decode_image(data, mime)
            return prepare_evidence(image, get_detector().detect(image))

        try:
            evidence = await run_in_threadpool(analyze)
        except InvalidImage as error:
            raise HTTPException(422, str(error)) from error
        except DetectorUnavailable as error:
            raise HTTPException(503, "Vision model unavailable") from error

        async def apply(site: Document, session: Any) -> Document:
            return await stage_cleanup(store, site, actor, payload, evidence, session)

        return await change(
            store, actor, site_id, key, "cleanup.upload", payload, "Cleanup evidence submitted", apply
        )

    @router.post("/{site_id}/receipts", response_model=WorkflowResult)
    async def upload_receipt(
        site_id: SiteId,
        payload: FacilityReceipt,
        actor: Scope,
        store: Storage,
        key: Key,
    ) -> WorkflowResult:
        require_role(actor, "recycler")

        async def apply(site: Document, session: Any) -> Document:
            return await stage_receipt(store, site, actor, payload, session)

        return await change(
            store, actor, site_id, key, "receipt.submit", payload, "Recycler acknowledged receipt", apply
        )

    async def review_site(
        site_id: str,
        payload: Review,
        actor: Actor,
        store: SiteStore,
        key: str,
        operation: Literal["cleanup", "receipt", "complete"],
    ) -> WorkflowResult:
        require_role(actor, "verifier")

        async def apply(site: Document, session: Any) -> Document:
            return await record_review(store, site, actor, payload, operation, session)

        return await change(store, actor, site_id, key, f"{operation}.review", payload, payload.reason, apply)

    @router.post("/{site_id}/cleanup/review", response_model=WorkflowResult)
    async def review_cleanup(
        site_id: SiteId,
        payload: CleanupReview,
        actor: Scope,
        store: Storage,
        key: Key,
    ) -> WorkflowResult:
        return await review_site(site_id, payload, actor, store, key, "cleanup")

    @router.post("/{site_id}/receipts/review", response_model=WorkflowResult)
    async def verify_receipt(
        site_id: SiteId,
        payload: Review,
        actor: Scope,
        store: Storage,
        key: Key,
    ) -> WorkflowResult:
        return await review_site(site_id, payload, actor, store, key, "receipt")

    @router.post("/{site_id}/complete", response_model=WorkflowResult)
    async def complete(
        site_id: SiteId,
        payload: Review,
        actor: Scope,
        store: Storage,
        key: Key,
    ) -> WorkflowResult:
        return await review_site(site_id, payload, actor, store, key, "complete")

    return router
