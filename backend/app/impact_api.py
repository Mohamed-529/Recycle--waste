"""Aggregate only the verified receipt attached to a completed site."""

from decimal import Decimal
from typing import Annotated, cast

from fastapi import APIRouter, HTTPException, Query
from pymongo.errors import PyMongoError
from starlette.concurrency import run_in_threadpool

from .actors import require_role
from .impact import FactorsUnavailable, ImpactSummary, Window, load_factors, summarize
from .receipts import RecoveryMaterial
from .recovery_api import Scope, Storage
from .site_store import Document, SiteStore

router = APIRouter(prefix="/api/impact")


def pipeline(tenant: str, window: Window) -> list[Document]:
    dataset: Document = (
        {"dataset": "demo"}
        if window.dataset == "demo"
        else {
            "dataset": {"$in": ["operational", None]},
        }
    )
    return [
        {
            "$match": {
                "tenant": tenant,
                "receipt_state": "verified",
                "measured_at": {"$gte": window.start, "$lt": window.end},
                **dataset,
            }
        },
        {
            "$lookup": {
                "from": "sites",
                "localField": "site_id",
                "foreignField": "_id",
                "as": "site",
                "pipeline": [
                    {"$match": {"tenant": tenant, "status": "VERIFIED"}},
                    {"$project": {"receipt_id": 1}},
                ],
            }
        },
        {"$unwind": "$site"},
        {"$match": {"$expr": {"$eq": ["$site.receipt_id", "$_id"]}}},
        {"$group": {"_id": "$material", "grams": {"$sum": {"$toDecimal": "$net_g"}}, "count": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
    ]


async def rows_from_store(
    store: SiteStore, tenant: str, window: Window
) -> list[tuple[RecoveryMaterial, Decimal, int]]:
    await store.initialize()
    rows = await store.db.receipts.aggregate(pipeline(tenant, window), maxTimeMS=3000).to_list(length=6)
    return [(cast(RecoveryMaterial, row["_id"]), row["grams"].to_decimal(), row["count"]) for row in rows]


@router.get("/summary", response_model=ImpactSummary)
async def summary(actor: Scope, store: Storage, window: Annotated[Window, Query()]) -> ImpactSummary:
    require_role(actor, "dispatcher", "verifier")
    try:
        factors = await run_in_threadpool(load_factors)
        rows = await rows_from_store(store, actor.tenant, window)
        return summarize(rows, factors, actor.tenant, window)
    except (PyMongoError, FactorsUnavailable) as error:
        raise HTTPException(503, "Impact data is temporarily unavailable") from error
