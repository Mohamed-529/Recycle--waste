# Loopline

Loopline is a waste recovery workspace for Arbiter Hacks V1’s Rethinking Waste track. Capture a site, identify visible litter, group recurring reports, coordinate recovery, verify recycler receipts, and measure the kilograms accepted.

## Roles

- **Reporter** analyzes an image and submits an evidence-backed waste report with consent.
- **Dispatcher** triages a site and assigns a collector and recycler.
- **Collector** accepts work, records pickup and delivery, and submits cleanup evidence.
- **Recycler** submits an acknowledged weighing linked to its source receipt.
- **Verifier** checks cleanup and receipt evidence independently and closes recovery.

## Run it

Use the [release setup](docs/phase-9-release.md) for TLS containers, a persistent MongoDB replica set, and runtime credential provisioning. For development, install backend/requirements-dev.txt, mount a reviewed local ONNX model and provide scoped credentials as described in the [detection](docs/phase-1-detection.md) and [geospatial](docs/phase-3-geospatial.md) guides. Launch FastAPI on port 8190 and run npm ci then npm run dev in frontend. Vite proxies the API on the same origin.

## Verification

Run python scripts/ui_gate.py with the model and Mongo test settings. The gate combines frontend lint, strict TypeScript, unit tests, browser/accessibility checks, npm audit and the existing backend quality and real integration gate. See [phase evidence](docs/phase-status.md) and the [demo plan](docs/submission-demo.md).

## Limits and attribution

The verified smoke model detects general litter. Locality rules and field calibration are required for material-specific decisions. Test receipts are labeled Demo and actual recoveries require participating facilities. CO₂e is modeled only when regional factors are configured. The map intentionally shows masked coordinates and uses no external tile service.

JunkSnap informed the architecture research. Loopline’s implementation and UI were authored independently. See the [source and license register](docs/source-provenance.md), including the separate model artifact terms in the detection guide.
