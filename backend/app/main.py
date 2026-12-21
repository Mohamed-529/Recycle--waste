from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .detection_api import routes
from .domain import Assessment, AssessmentRequest, assess
from .impact_api import router as impact_router
from .onnx_detector import configured_detector
from .readiness import readiness_routes
from .recovery_api import verification_routes
from .recovery_views import router as recovery_views
from .session_api import router as session_router
from .site_api import site_routes
from .site_store import SiteStore, configured_store
from .vision import Detector
from .workflow_api import router as workflow_router


def create_app(
    get_detector: Callable[[], Detector] = configured_detector,
    get_store: Callable[[], SiteStore | None] = configured_store,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(api: FastAPI) -> AsyncIterator[None]:
        store = get_store()
        api.state.site_store = store
        try:
            yield
        finally:
            if store is not None:
                store.client.close()

    api = FastAPI(title="Waste Recovery API", version="0.1.0", lifespan=lifespan)
    api.state.site_store = None

    @api.get("/healthz")
    def healthz():
        return {
            "status": "ok",
            "vision_model": "configured" if configured_detector.cache_info().currsize else "not_configured",
        }

    @api.post("/v1/assess", response_model=Assessment)
    def classify(request: AssessmentRequest):
        return assess(request)

    api.include_router(routes(get_detector))
    api.include_router(site_routes(get_detector))
    api.include_router(workflow_router)
    api.include_router(verification_routes(get_detector))
    api.include_router(recovery_views)
    api.include_router(impact_router)
    api.include_router(session_router)
    api.include_router(readiness_routes(get_detector))
    return api


app = create_app()
