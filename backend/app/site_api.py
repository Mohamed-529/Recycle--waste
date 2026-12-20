"""Authenticated report intake and privacy-masked geospatial queries."""

from collections.abc import Callable
from hashlib import sha256
from hmac import compare_digest
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import ValidationError
from pymongo.errors import PyMongoError
from starlette.concurrency import run_in_threadpool

from .actors import Actor, require_role, signed_in
from .detection_api import read_upload
from .site_models import Features, Point, PreparedEvidence, ReportResult, SiteReport, prepare_evidence
from .site_store import SiteConflict, SiteStore
from .vision import Detector, DetectorUnavailable, InvalidImage, decode_image

SITE_UPLOAD = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["image", "metadata"],
                    "properties": {
                        "image": {"type": "string", "format": "binary"},
                        "metadata": {"type": "string"},
                    },
                }
            }
        },
    },
}


def get_site_store(request: Request) -> SiteStore:
    store: SiteStore | None = request.app.state.site_store
    if store is None:
        raise HTTPException(503, "Site storage is unavailable")
    return store


def site_routes(get_detector: Callable[[], Detector]) -> APIRouter:
    router = APIRouter(prefix="/api/sites")

    @router.post("/report", response_model=ReportResult, openapi_extra=SITE_UPLOAD)
    async def report(
        request: Request,
        actor: Annotated[Actor, Depends(signed_in)],
        store: Annotated[SiteStore, Depends(get_site_store)],
        key: Annotated[str, Header(alias="Idempotency-Key", pattern=r"^[a-zA-Z0-9_-]{1,100}$")],
    ) -> ReportResult:
        require_role(actor, "reporter")
        data, mime, metadata = await read_upload(request, report=True)
        try:
            if metadata is None:
                raise ValueError("Missing report metadata")
            payload = SiteReport.model_validate_json(metadata)
            if not compare_digest(sha256(data).hexdigest(), payload.evidence_sha256.lower()):
                raise ValueError("Image digest does not match")
        except (ValidationError, ValueError) as error:
            raise HTTPException(422, "Invalid consent, coordinates, accuracy or evidence digest") from error

        def process() -> PreparedEvidence:
            image = decode_image(data, mime)
            return prepare_evidence(image, get_detector().detect(image))

        try:
            evidence = await run_in_threadpool(process)
            return await store.report(actor, key, payload, evidence)
        except InvalidImage as error:
            raise HTTPException(422, str(error)) from error
        except SiteConflict as error:
            raise HTTPException(409, str(error)) from error
        except (DetectorUnavailable, PyMongoError) as error:
            raise HTTPException(503, "Report processing is temporarily unavailable") from error

    @router.get("/nearby", response_model=Features)
    async def nearby(
        actor: Annotated[Actor, Depends(signed_in)],
        store: Annotated[SiteStore, Depends(get_site_store)],
        lon: Annotated[float, Query(ge=-180, le=180)],
        lat: Annotated[float, Query(ge=-90, le=90)],
        radius_m: Annotated[int, Query(ge=1, le=5000)] = 1000,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
    ) -> Features:
        try:
            return await store.nearby(actor, Point(coordinates=(lon, lat)), radius_m, limit)
        except PyMongoError as error:
            raise HTTPException(503, "Site storage is temporarily unavailable") from error

    return router
