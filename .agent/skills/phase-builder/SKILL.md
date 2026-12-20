---
name: phase-builder
description: Execute approved phases sequentially with a combined implementation, testing, security and quality gate.
---
# Workflow
1. Read AGENTS.md once, phase-status.md, docs/quality-gate.md and the active section of docs/re-04-spec.md using targeted reads.
2. Inspect affected contracts and tests; implement the active scope and its regression/security tests together. No future-phase work. For phases 8–9, follow docs/ui-release-gates.md.
3. Run targeted tests while iterating; run `python scripts/quality_gate.py` from root once for the phase gate (use --integration for required live checks). Verify actual live-test outcomes; skips do not count. For phases 8–9 also run the combined frontend/browser/accessibility/security/release checks applicable to that phase.
4. Fix failures without weakening tests or disabling scanners. Record passing checks, coverage, integration evidence and blockers in phase-status.md.
5. Commit each verified phase; automatically continue through the approved range. Stop on essential blockers or at the final requested phase.
