from fastapi import FastAPI
from .domain import Assessment, AssessmentRequest, assess

app = FastAPI(title="Waste Recovery API", version="0.1.0", description="Early policy prototype; no live vision inference")

@app.get("/healthz")
def healthz():
    return {"status": "ok", "vision_model": "not_configured"}

@app.post("/v1/assess", response_model=Assessment)
def classify(request: AssessmentRequest):
    return assess(request)
