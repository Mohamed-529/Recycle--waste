"""Bounded multipart entry point for CPU inference."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.requests import ClientDisconnect
from starlette.types import Message

from .material_policy import Condition, MaterialAssessment, PolicyUnavailable, assess_material, load_policies
from .vision import (
    IMAGE_TYPES,
    MAX_IMAGE_BYTES,
    DetectionResult,
    Detector,
    DetectorUnavailable,
    InvalidImage,
    decode_image,
)

MULTIPART_OVERHEAD = 64 * 1024
UPLOAD_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["image"],
                    "properties": {"image": {"type": "string", "format": "binary"}},
                }
            }
        },
    },
}


async def read_upload(request: Request, *, report: bool = False) -> tuple[bytes, str, str | None]:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "multipart/form-data":
        raise HTTPException(415, "Expected multipart/form-data")
    body = bytearray()
    try:
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_IMAGE_BYTES + MULTIPART_OVERHEAD:
                raise HTTPException(413, "Upload exceeds the request size limit")
            body.extend(chunk)
    except ClientDisconnect as error:
        raise HTTPException(400, "Incomplete upload") from error

    async def receive() -> Message:
        return {"type": "http.request", "body": bytes(body), "more_body": False}

    async with Request(request.scope, receive).form(
        max_files=1, max_fields=int(report), max_part_size=4096
    ) as form:
        image = form.get("image")
        if not isinstance(image, UploadFile):
            raise HTTPException(422, "Missing image upload")
        mime = image.content_type
        if mime is None or mime not in IMAGE_TYPES:
            raise HTTPException(415, "Upload a JPEG, PNG or WebP image")
        data = await image.read(MAX_IMAGE_BYTES + 1)
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(413, "Image exceeds the upload size limit")
        metadata = form.get("metadata")
        return data, mime, metadata if isinstance(metadata, str) else None


def routes(get_detector: Callable[[], Detector]) -> APIRouter:
    router = APIRouter()

    async def detect(request: Request) -> DetectionResult:
        data, mime, _ = await read_upload(request)

        def infer() -> DetectionResult:
            return get_detector().detect(decode_image(data, mime))

        try:
            return await run_in_threadpool(infer)
        except InvalidImage as error:
            raise HTTPException(422, str(error)) from error
        except DetectorUnavailable as error:
            raise HTTPException(503, "Vision model unavailable") from error

    router.add_api_route(
        "/api/detect", detect, methods=["POST"], response_model=DetectionResult, openapi_extra=UPLOAD_BODY
    )

    @router.post("/api/materials/assess", response_model=MaterialAssessment, openapi_extra=UPLOAD_BODY)
    async def assess(
        request: Request,
        locality: Annotated[str, Query(pattern=r"^[a-z0-9-]{1,64}$")],
        condition: Condition = "unknown",
    ) -> MaterialAssessment:
        evidence = await detect(request)
        try:
            policy = (await run_in_threadpool(load_policies)).get(locality)
        except PolicyUnavailable as error:
            raise HTTPException(503, "Locality policy unavailable") from error
        return assess_material(evidence, locality, condition, policy, datetime.now(UTC).date())

    return router
