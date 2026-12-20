from collections.abc import Callable

from fastapi import FastAPI

from .detection_api import routes
from .domain import Assessment, AssessmentRequest, assess
from .onnx_detector import configured_detector
from .vision import Detector


def create_app(get_detector: Callable[[], Detector] = configured_detector) -> FastAPI:
    api = FastAPI(title="Waste Recovery API", version="0.1.0")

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
    return api


app = create_app()
