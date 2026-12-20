# Recycle--waste

Independent waste recovery and recycling operations prototype for Arbiter Hacks V1 — Rethinking Waste track.

**Status:** architecture and local-first backend foundation in progress. No trained waste-vision model, live collector network, or measured recycling impact is claimed yet.

## Goal
Move from `report a dump` to `identify material → verify evidence → dispatch recovery → verify collection → measure diversion`.

## Engineering
- Python 3.11+ / FastAPI for typed APIs and deterministic domain rules.
- MongoDB GeoJSON/2dsphere for production geospatial indexing (planned; initial local prototype will be isolated).
- Vision models behind provider interfaces; real inference must be evidenced before being advertised.
- React / TypeScript interface, background tasks, and deployment to follow core verification.

## Study / attribution
The engineering study was informed by [JunkSnap](https://github.com/Girish-Garg/JunkSnap), supplied for analysis under AGPL-3.0. No JunkSnap source code is included in this repository. The architecture notes document separately what was observed and what is original or proposed. If source is later reused, licensing obligations must be reassessed.

## Roadmap
See `docs/re-01-02-blueprint.md`, `docs/re-03-drawbacks.md`, and `docs/re-04-architecture.md`. The implementation will prioritize verifiable detection, recycling decisions, geospatial deduplication, recovery lifecycle and honest measured outcomes. Do not present mocks as live provider results.

## Hackathon integrity
Use real commit dates. Credit referenced projects, models, datasets and services. Confirm organizer policy on reuse / pre-existing work before submitting.
