# Loopline release

## Container setup

Use Docker Engine with Compose, Python 3.12, Node 24 and OpenSSL. The API and web images are multistage, run as non-root with dropped capabilities, and pin the base image digests. Python runtime versions are in deploy/runtime.lock and the npm lockfile pins the browser build. The Mongo data volume survives service recreation. The replica key, administrator password, application URI, actor hashes and TLS material are mounted to the individual services that need them. [Docker Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)

Use a private runtime directory outside the checkout. Create the directory with the provision command. Retrieve the role credentials from the private actor-access.json file. Supply your own certificate chain and key on an authorized staging host with --tls-cert and --tls-key. With neither flag the script creates a short-lived localhost certificate. Protect the runtime directory and backup storage with host file permissions. Mount files are read-only and only the selected services receive them.

```sh
python deploy/provision.py /private/loopline-runtime /private/litter.onnx --digest APPROVED_SHA256
docker compose -f deploy/compose.yaml --env-file /private/loopline-runtime/release.env up --build -d --wait
curl --cacert /private/loopline-runtime/tls.crt https://localhost:8443/readyz
```

Model, weights and assessment limits are described in [Phase 1](phase-1-detection.md). The operator may edit the private policy and factors JSON files and recreate the API. Empty rules yield unknown recyclability and empty factors yield unavailable CO₂e. The HTTPS listener defaults to loopback. Mongo and FastAPI have no published ports. Nginx rejects foreign browser origins, applies API rate and upload limits, and sends content, framing and transport security headers. The API separates liveness from model, writable replica and indexing readiness.

## Verification and recovery

Run python scripts/ui_gate.py with the real inference fixtures and a disposable test replica set. For the deployed image test, use a fresh isolated Compose project and run python deploy/browser_smoke.py /private/loopline-runtime /private/litter.jpg. The script checks HTTPS with the local certificate or normal public trust, tests an unauthorized browser origin, and then runs the real Chromium flows. The temporary localhost certificate is accepted only in the isolated browser smoke after trust validation. Use an empty test dataset because the tests create labeled demo records.

Run Trivy image scans on the built API and web images and the pinned database image. Run Trivy configuration scans on deploy and record HIGH/CRITICAL outcomes. [Trivy image scanning](https://trivy.dev/docs/latest/target/container_image/)

Keep the last verified images and config before rolling forward. Roll back by restoring the previous image tag and runtime config, then check readiness and replay the smoke in an isolated project. Take a Mongo archive using mongodump with an administrator secret from a private tools config. Restore first into a separate database using mongorestore --nsFrom and --nsTo. Check the restored verified receipt and site counts before scheduling any production restore. Avoid deleting a running release volume during rollback.

## Local release evidence

- The candidate images `loopline-api:r830794f2` and `loopline-web:r830794f2` were built from staged source tree `830794f2c929150431b491860548b5b8fd6e0ea8`. The subsequent browser change scoped the closure test to its form to eliminate a selector race.
- The combined gate passed frontend lint, build, four Vitest tests and npm audit. The backend gate passed 48 offline and eight real ONNX/MongoDB tests at 94.48% branch-aware coverage, plus Ruff, mypy, Bandit, pip-audit, pip check and secret scanning. The two real Chromium flows passed on the browser lane rerun after the selector correction.
- The isolated release used authenticated Mongo and TLS. The release smoke at `https://localhost:8445` verified certificate trust, readiness, a foreign browser origin returning 403, keyboard/mobile accessibility and a real workflow across all five roles. The labeled fixture yielded 10.2 kg of receipt-backed demo impact.
- Readiness returned 503 with Mongo stopped and with the model path missing. Rolling back to `r851a64ec` and redeploying `r830794f2` both reached healthy. After redeploy, the source and separately restored Mongo database each held one site and one verified receipt.
- Trivy 0.77.0 found no embedded secrets in the three images. Updating the three BusyBox packages to 1.37.0-r35 cleared nine HIGH web findings. The API base scan reported 77 HIGH and two CRITICAL package findings without fixed versions in its Debian scan metadata. The pinned Mongo image reported 107 HIGH and one CRITICAL findings, including Ubuntu packages and bundled Go and JavaScript tools. The storage network is internal and Mongo has no published port during local verification. These controls do not close the image findings.
- Phase 9 remains partial. Public staging credentials were unavailable, and the API and database image security gate is open. The local demo is reproducible and has no publicly deployed URL.

Trivy configuration checks found zero HIGH or CRITICAL findings across both Dockerfiles. The critical image findings were CVE-2025-7458 and CVE-2023-45853 on the API base and CVE-2025-68121 in a bundled Mongo tool. The database scan lists upstream fixed versions for its findings. The pinned image still contains the reported packages and binaries.
