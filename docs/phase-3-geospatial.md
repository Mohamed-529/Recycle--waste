# Geospatial report intake

Configure WASTE_MONGO_URI for a replica set and WASTE_MONGO_DATABASE for the application database. Set WASTE_CREDENTIALS_PATH to an operator-owned JSON array of actor records with id, tenant, role and token_sha256. Provision high-entropy opaque bearer tokens separately from their hashes. Protect the configuration file and restart workers to load changes. Integration uses WASTE_TEST_MONGO_URI and a uniquely named disposable database.

POST /api/sites/report takes multipart image and a metadata text field containing GeoJSON location, accuracy_m, explicit consent and the original evidence_sha256. It requires a bearer with reporter role and an Idempotency-Key. The endpoint computes its own digest and detection. The private database stores a blurred derivative, evidence features and digests. Original bytes are discarded. The derivative is never returned by the map endpoint.

Writes transact under a shared tenant guard. Candidate search uses GeoJSON 2dsphere within 30 m across geohash boundaries. Geohash-7 is recorded for optional future partitioning. Exact canonical image repeats within that radius attach to one site. Near-but-different reports require review. A versioned normalized grayscale spatial descriptor produces a cosine similarity review hint, with WASTE_MONGO_SIMILARITY_REVIEW defaulting to 0.82. The hint is uncalibrated and cannot merge distinct images on its own.

GET /api/sites/nearby takes lon, lat, optional radius_m (up to 5000) and optional limit (up to 100). It queries an indexed masked location so distance probing does not search exact report coordinates. Only opaque site IDs, masked points and status are returned to authenticated actors in the same tenant. [MongoDB GeoJSON and spatial queries](https://www.mongodb.com/docs/manual/geospatial-queries/) · [MongoDB transactions](https://www.mongodb.com/docs/manual/core/transactions/)

## Recovery dispatch

PATCH /api/sites/{site_id}/status uses an Idempotency-Key and JSON status, revision and reason. ASSIGNED additionally requires collector_id and facility_id for same-tenant actor records with collector and recycler roles. Only the assigned collector may accept, start transit, report collection or deliver. A dispatcher triages, assigns or resolves review and cancellation branches. Status updates and append-only audit events commit together with optimistic revision checks. GET /api/sites/{site_id}/assignment exposes exact coordinates only to the assigned parties and scoped dispatchers or verifiers. This is internal dispatch and does not call an external carrier.
