# ReclaimLoop UI verification

The React interface uses real same-origin FastAPI routes. A bearer token is entered at sign-in and stays in memory until sign-out or reload. Session and work-queue endpoints return scoped views. Only assignment and verification routes provide restricted location or evidence. The map and accessible list use masked coordinates. The MapLibre view uses a local grid background and makes no external tile requests.

Use Node 24 and npm with the committed lockfile. Run npm ci and npx playwright install chromium in frontend. Configure the pinned ONNX fixture from phase-1-detection.md, plus WASTE_TEST_MONGO_URI for a real disposable replica set. From the repository root run python scripts/ui_gate.py. Its browser lane starts the compiled frontend and API, provisions temporary identities for all five roles, uses a uniquely named database, and drops that database on exit. No browser tokens are saved to localStorage or sessionStorage.

Browser checks cover mobile and keyboard navigation, automated WCAG 2.1 AA checks, source-image validation, real CPU inference, scoped map and dispatch, cleanup and receipt review, revision conflict and idempotent retry, and verified demo totals. The reviewer decisions and receipts in tests are demo fixtures. The smoke model recognizes general litter. Locality rules and field calibration determine whether a pilot can make material-specific decisions.

Reference interfaces: [MapLibre GL JS](https://maplibre.org/maplibre-gl-js/docs/API/classes/Map/) and [Playwright accessibility testing](https://playwright.dev/docs/accessibility-testing). Versions are in the npm lockfile.
