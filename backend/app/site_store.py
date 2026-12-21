"""MongoDB stores site and report updates in a tenant-serialized transaction."""

import asyncio
from datetime import UTC, datetime
from math import cos, pi
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from pymongo import GEOSPHERE
from pymongo.errors import DuplicateKeyError
from pymongo.read_concern import ReadConcern
from pymongo.write_concern import WriteConcern

from .actors import Actor
from .site_models import Feature, Features, Point, PreparedEvidence, ReportResult, SiteReport

RADIUS_M = 30
EARTH_RADIUS_M = 6_371_009
Document = dict[str, Any]


class SiteSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="WASTE_MONGO_")
    uri: str = ""
    uri_file: Path | None = None
    database: str = "waste_recovery"
    similarity_review: float = Field(default=0.82, ge=0, le=1)


class SiteConflict(ValueError):
    pass


def candidate_query(tenant: str, point: Point, radius: int, field: str = "location") -> Document:
    return {
        "tenant": tenant,
        field: {"$geoWithin": {"$centerSphere": [list(point.coordinates), radius / EARTH_RADIUS_M]}},
    }


class SiteStore:
    def __init__(self, uri: str, database: str, similarity_review: float = 0.82) -> None:
        self.similarity_review = similarity_review
        self.client: AsyncIOMotorClient[Document] = AsyncIOMotorClient(
            uri, serverSelectionTimeoutMS=3000, tz_aware=True
        )
        self.db = self.client[database]
        self._lock = asyncio.Lock()
        self._initialized = False

    async def initialize(self) -> None:
        async with self._lock:
            if self._initialized:
                return
            await self.db.sites.create_index([("tenant", 1), ("location", GEOSPHERE)])
            await self.db.sites.create_index([("tenant", 1), ("public_location", GEOSPHERE)])
            await self.db.reports.create_index([("tenant", 1), ("actor_id", 1), ("key", 1)], unique=True)
            await self.db.sites.create_index([("tenant", 1), ("anchor", 1)], unique=True)
            await self.db.receipts.create_index(
                [("tenant", 1), ("receipt_state", 1), ("dataset", 1), ("measured_at", 1)]
            )
            self._initialized = True

    async def report(
        self,
        actor: Actor,
        key: str,
        request: SiteReport,
        evidence: PreparedEvidence,
    ) -> ReportResult:
        await self.initialize()
        scope = {"tenant": actor.tenant, "actor_id": actor.id, "key": key}
        fingerprint = request.model_dump(mode="json")
        report_id, new_site_id = uuid4().hex, uuid4().hex

        async def transaction(session: Any) -> ReportResult:
            await self.db.guards.update_one({"_id": actor.tenant}, {"$inc": {"revision": 1}}, session=session)
            previous = await self.db.reports.find_one(scope, session=session)
            if previous:
                if previous["request"] != fingerprint:
                    raise SiteConflict("Idempotency key already used for another report")
                return ReportResult.model_validate(previous["result"])
            query = candidate_query(actor.tenant, request.location, RADIUS_M)
            nearby = await self.db.sites.find(query, session=session).limit(100).to_list(length=100)
            anchor = await self.db.sites.find_one(
                {"tenant": actor.tenant, "anchor": evidence.sha256},
                session=session,
            )
            if anchor and anchor["_id"] not in {site["_id"] for site in nearby}:
                raise SiteConflict("The same evidence is already anchored outside this location")
            site_id = anchor["_id"] if anchor else new_site_id
            if anchor:
                outcome: Literal["created", "merged", "needs_review"] = "merged"
            else:
                # Near-but-different images await review while similarity thresholds are uncalibrated.
                outcome = (
                    "needs_review"
                    if nearby
                    or request.accuracy_m > RADIUS_M
                    or not evidence.descriptor
                    or not evidence.detection.detections
                    else "created"
                )
                await self.db.sites.insert_one(
                    {
                        "_id": site_id,
                        "tenant": actor.tenant,
                        "location": request.location.model_dump(mode="json"),
                        "public_location": masked_point(request.location.model_dump()).model_dump(
                            mode="json"
                        ),
                        "anchor": evidence.sha256,
                        "geohash7": _geohash(request.location),
                        "status": "REPORTED",
                        "revision": 0,
                        "review_required": outcome == "needs_review",
                        "created_at": datetime.now(UTC),
                    },
                    session=session,
                )
            closest_similarity = max(
                (
                    sum(
                        a * b
                        for a, b in zip(evidence.descriptor, item["evidence"]["descriptor"], strict=True)
                    )
                    for item in await self.db.reports.find(
                        {
                            "tenant": actor.tenant,
                            "result.site_id": {"$in": [item["_id"] for item in nearby]},
                            "evidence.descriptor_version": evidence.descriptor_version,
                            "evidence.descriptor.63": {"$exists": True},
                        },
                        {"evidence.descriptor": 1},
                        session=session,
                    )
                    .limit(100)
                    .to_list(length=100)
                    if evidence.descriptor
                ),
                default=None,
            )
            result = ReportResult(report_id=report_id, site_id=site_id, disposition=outcome)
            await self.db.reports.insert_one(
                {
                    "_id": report_id,
                    **scope,
                    "request": fingerprint,
                    "evidence": evidence.model_dump(),
                    "result": result.model_dump(),
                    "candidate_similarity": closest_similarity,
                    "candidate_likely_match": closest_similarity is not None
                    and closest_similarity >= self.similarity_review,
                    "created_at": datetime.now(UTC),
                },
                session=session,
            )
            return result

        try:
            await self.db.guards.update_one(
                {"_id": actor.tenant}, {"$setOnInsert": {"revision": 0}}, upsert=True
            )
        except DuplicateKeyError:
            # A concurrent first request created this tenant guard.
            pass
        async with await self.client.start_session() as session:
            return await session.with_transaction(
                transaction,
                read_concern=ReadConcern("snapshot"),
                write_concern=WriteConcern("majority"),
            )

    async def nearby(self, actor: Actor, point: Point, radius: int, limit: int) -> Features:
        await self.initialize()
        query = candidate_query(actor.tenant, point, radius, "public_location")
        rows = await self.db.sites.find(query).sort("_id").limit(limit).to_list(length=limit)
        return Features(
            features=[
                Feature(
                    id=row["_id"],
                    geometry=Point.model_validate(row["public_location"]),
                    properties={"status": row["status"]},
                )
                for row in rows
            ]
        )


def masked_point(location: Document) -> Point:
    lon, lat = location["coordinates"]
    # Approximately one kilometer at the equator; latitude-aware longitude granularity.
    step = min(180.0, 0.01 / max(0.01, cos(lat * pi / 180)))
    return Point(coordinates=(max(-180, min(180, round(lon / step) * step)), round(lat, 2)))


def _geohash(location: Point) -> str:
    import pygeohash

    lon, lat = location.coordinates
    return str(pygeohash.encode(lat, lon, precision=7))


def configured_store() -> SiteStore | None:
    settings = SiteSettings()
    uri = settings.uri_file.read_text(encoding="utf-8").strip() if settings.uri_file else settings.uri
    return SiteStore(uri, settings.database, settings.similarity_review) if uri else None
