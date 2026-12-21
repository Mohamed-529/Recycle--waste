"""Check the dependencies needed to accept new reports."""

from collections.abc import Callable

from fastapi import APIRouter, HTTPException, Request
from pymongo.errors import PyMongoError
from starlette.concurrency import run_in_threadpool

from .site_api import get_site_store
from .vision import Detector, DetectorUnavailable


def readiness_routes(detector: Callable[[], Detector]) -> APIRouter:
    router = APIRouter()

    @router.get("/readyz")
    async def ready(request: Request) -> dict[str, str]:
        store = get_site_store(request)
        try:
            await run_in_threadpool(detector)
            state = await store.client.admin.command("hello")
            if not state.get("setName") or not state.get("isWritablePrimary"):
                raise HTTPException(503, "Writable replica set unavailable")
            await store.initialize()
        except DetectorUnavailable as error:
            raise HTTPException(503, "Vision model unavailable") from error
        except PyMongoError as error:
            raise HTTPException(503, "Site storage unavailable") from error
        return {"status": "ready"}

    return router
