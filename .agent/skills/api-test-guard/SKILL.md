---
name: api-test-guard
description: Separate deterministic offline API tests from mandatory real integration checks.
---
# Test guardrails
- Use dependency injection for fake detectors/embedding/repositories in unit tests; never allow test implementations as runtime fallback in production.
- Missing model: test explicit 503 or unverified review. Configure genuine ONNX weights for live integration; no implicit downloads during unit tests.
- Use httpx ASGITransport with appropriate lifespan management or FastAPI TestClient. Assert exact response schemas and status codes for invalid inputs, authorization, conflicts and transitions.
- In-memory repositories or mongomock-motor can test basic behavior; do not rely on them for 2dsphere, atomicity, transactions or concurrency. Use isolated real MongoDB for those gates.
- Run offline tests without external credentials; target fast execution, but never skip mandatory checks just to hit a time budget. Report integration skips separately.
