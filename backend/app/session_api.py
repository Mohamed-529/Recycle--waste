"""Minimal authenticated identity and recovery queue read models."""

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel
from pymongo.errors import PyMongoError

from .actors import Actor, credentials
from .recovery_api import Scope, Storage
from .workflow import WorkflowResult

router = APIRouter(prefix="/api")


class SessionView(BaseModel):
    actor: Actor
    assignees: list[Actor]


@router.get("/session", response_model=SessionView)
def session(actor: Scope, response: Response) -> SessionView:
    response.headers["Cache-Control"] = "no-store"
    assignees = (
        [
            Actor(id=item.id, tenant=item.tenant, role=item.role)
            for item in credentials()
            if item.tenant == actor.tenant and item.role in {"collector", "recycler"}
        ]
        if actor.role == "dispatcher"
        else []
    )
    return SessionView(actor=actor, assignees=assignees)


@router.get("/work-queue", response_model=list[WorkflowResult])
async def queue(actor: Scope, store: Storage, response: Response) -> list[WorkflowResult]:
    response.headers["Cache-Control"] = "no-store"
    scope: dict = {"tenant": actor.tenant}
    try:
        if actor.role == "reporter":
            reports = (
                await store.db.reports.find({**scope, "actor_id": actor.id}, {"result.site_id": 1})
                .sort("created_at", -1)
                .limit(100)
                .to_list(length=100)
            )
            scope["_id"] = {"$in": list({row["result"]["site_id"] for row in reports})}
        elif actor.role in {"collector", "recycler"}:
            scope["collector_id" if actor.role == "collector" else "facility_id"] = actor.id
        rows = (
            await store.db.sites.find(
                scope, {"status": 1, "revision": 1, "collector_id": 1, "facility_id": 1}
            )
            .sort("created_at", -1)
            .limit(100)
            .to_list(length=100)
        )
    except PyMongoError as error:
        raise HTTPException(503, "Recovery queue is temporarily unavailable") from error
    return [
        WorkflowResult(
            site_id=row["_id"],
            status=row["status"],
            revision=row["revision"],
            collector_id=row.get("collector_id"),
            facility_id=row.get("facility_id"),
        )
        for row in rows
    ]
