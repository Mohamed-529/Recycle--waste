# ReclaimLoop — Rethinking Waste demo

Use an isolated demo database, scoped five-role credentials provisioned outside the repository (never committed or displayed in recordings), and an unannotated test photo. Label every demonstration receipt under the `Demo` dataset. Keep bearer tokens, unmasked coordinates, and private receipt files out of screen captures.

## Reproducible local demo launch

1. Provision private runtime files outside the repository (for example `~/.reclaimloop-runtime/demo/`):
   - Verified ONNX model `litter.onnx` (SHA-256 `1b8606853e91e889ed6a9d4b8807357143cdab8f55d051fdf9bc097fe5d735e1`), `actors.json` (SHA-256 hashes only), `actor-access.json` (private local role tokens, mode `0600`), `policies.json` (`[]`), and `factors.json` (`[]`).
2. Start the API (`127.0.0.1:8190`) against an isolated replica-set database (`WASTE_MONGO_DATABASE=reclaimloop_demo`) and confirm `GET /readyz` returns `{"status":"ready"}`.
3. Start the frontend (`127.0.0.1:5173` via Vite or `https://localhost:8443` via `deploy/compose.yaml`) and sign in role-by-role using tokens from the private `actor-access.json` file.

## 2–3 minute walkthrough script

| Time | Show |
|---|---|
| 0:00–0:25 | Frame the waste handoff gap; reject an invalid upload (`plain.txt`) to show input guardrails, then select a real litter image. |
| 0:25–0:55 | Run live CPU ONNX inference (`Analyze image`), show normalized bounding boxes, and explain why general litter without a local rule stays `Recyclability undetermined`. |
| 0:55–1:20 | Enter coordinates with explicit consent, submit, replay `Submit report` to show idempotency, and locate the site on the masked MapLibre grid and accessible list. |
| 1:20–1:55 | Sign in as **Dispatcher** (`TRIAGED` -> `ASSIGNED`, showing `409` protection on stale revisions), then as **Collector** (`ACCEPTED` -> `DELIVERED` + after-cleanup photo). |
| 1:55–2:25 | Sign in as **Verifier** to compare privacy-blurred before/after evidence and approve cleanup; sign in as **Recycler** to submit a `Demo` weighing (`10.2 kg` net) with client-side receipt SHA-256 (duplicate receipt ID returns `409`); return as **Verifier** to approve the receipt and close recovery (`VERIFIED`). |
| 2:25–2:50 | Open **Impact**, query `Demo` dataset to show `10.2 kg` from `1` verified receipt (`CO₂e` unconfigured/`null`), then switch to `Operational` to confirm strict zero-leak separation (`0.000 kg`). |

## Theme measurement paragraph

ReclaimLoop targets recoverable waste that is reported without a documented handoff to an accepting recycler. We measure facility-accepted net kilograms by material from unique, independently verified receipts linked to completed recoveries. A field pilot would also track undetermined assessments, rejected cleanup or receipt evidence, and time to collection. The demonstration validates the end-to-end technical workflow using explicitly labeled `Demo` test receipts; measured demonstration kilograms are not field impact, which requires real collector and recycling facility participation.
