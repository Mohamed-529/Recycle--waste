---
name: phase-builder
description: Implement one requested phase with scoped reads and mandatory verification.
---
# Workflow
1. Read AGENTS.md once, phase-status.md and the requested section of docs/re-04-spec.md using targeted line reads.
2. Inspect only affected existing contracts, implementation and tests; search narrowly if needed.
3. Implement the complete requested scope. Avoid future-phase files. Preserve prior behavior; add focused regression tests.
4. Run targeted tests while iterating, then `cd backend && python -m pytest -q` once for the gate. Run real integration checks required by that phase.
5. Update docs/phase-status.md with actual evidence. If blocked, mark partial/blocked and state the missing input. Stop without advancing phase.
