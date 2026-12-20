# Recycle Waste

A waste recovery and recycling operations prototype for Arbiter Hacks V1 — Rethinking Waste.

## Mission
Turn waste reports into actionable recovery workflows and verifiable recycling outcomes.

## Product workflow
Capture waste evidence → identify material → assess recyclability → deduplicate reports → coordinate collection → verify recovery → measure diversion.

## Implementation status
The initial FastAPI assessment policy accepts user-supplied material observations and flags ambiguous or contaminated materials for review. Live vision inference, geospatial persistence, collection dispatch and verified impact reporting are planned. Automated tests are included; execution status is not yet verified.

## Architecture
- Python / FastAPI: typed API contracts and assessment policy.
- MongoDB / GeoJSON: planned spatial indexing and persistence.
- React / TypeScript: planned citizen and operator interfaces.
- Provider-independent vision and evidence processing: planned.

## Local development
```bash
cd backend
python -m venv .venv
# Activate the virtual environment for your OS.
pip install -r requirements.txt
pytest -q
uvicorn app.main:app --reload
```

API documentation: http://127.0.0.1:8000/docs

## Engineering documentation
- [Architecture and roadmap](docs/re-04-architecture.md)
- [Research and source attribution](docs/re-01-02-blueprint.md)
- [Engineering tradeoffs](docs/re-03-drawbacks.md)

Measured recycling outcomes will require verified recovery receipts. Estimated environmental impact will be reported separately.
