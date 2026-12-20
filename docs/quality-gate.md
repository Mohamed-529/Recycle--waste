# Combined implementation and quality gate

Install once in an isolated Python 3.11+ virtual environment:
```sh
python -m pip install -r backend/requirements-dev.txt
```
After implementing each phase, run from root:
```sh
python scripts/quality_gate.py
```
For required real integration checks (configure real model and isolated database first):
```sh
python scripts/quality_gate.py --integration
```

Checks: Ruff lint/format, mypy, pytest + branch coverage (85% minimum overall), Bandit (medium/high findings), pip-audit, pip check, detect-secrets for tracked files. GitHub Actions runs the offline regression gate on relevant changes. Stage new intended files before the gate so the tracked-file secret scanner includes them. The dependency audit requires network access; failures are not silently waived. Secret findings are reported by location only. Review false positives individually; never disable entire tools or lower thresholds to get a pass.

Tests marked integration must fail on missing required configuration when explicitly selected. No skipped integration tests count as a phase pass: record actual passing live checks and expected assertions. Test real ONNX inference, Mongo spatial/atomic operations, auth/authorization, replay/idempotency, input abuse, receipt integrity and end-to-end recovery as each feature arrives. Run required performance checks separately as specified by the phase contract. Coverage is a floor, not proof of correctness. Do not claim security certification or deployment readiness from scans.

The starting baseline has not been run against this expanded gate. Fix genuine findings during the next phase. Tools are version-bounded but not lockfile-pinned; freeze the resolved environment before release. CI checks do not cover real infrastructure or enforce branch protection by themselves.

Secret review records identify individually checked public evidence values by file, detector and finding fingerprint. New findings still fail the scan.
