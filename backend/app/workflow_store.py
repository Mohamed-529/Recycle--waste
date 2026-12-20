"""Atomic site updates, audit events and operation-scoped idempotency."""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from hashlib import sha256
from json import dumps
from typing import Any

from pymongo.errors import DuplicateKeyError
from pymongo.read_concern import ReadConcern
from pymongo.write_concern import WriteConcern

from .actors import Actor
from .site_store import Document, SiteStore
from .workflow import WorkflowError, WorkflowResult

Mutation = Callable[[Document, Any], Awaitable[Document]]


async def mutate_site(
    store: SiteStore,
    actor: Actor,
    site_id: str,
    key: str,
    operation: str,
    revision: int,
    payload: Document,
    reason: str,
    mutation: Mutation,
) -> WorkflowResult:
    scope = {"tenant": actor.tenant, "actor_id": actor.id, "operation": operation, "key": key}
    event_id = sha256(dumps(scope, sort_keys=True).encode()).hexdigest()
    fingerprint = sha256(dumps({"site_id": site_id, "payload": payload}, sort_keys=True).encode()).hexdigest()

    async def replay(session: Any = None) -> WorkflowResult | None:
        event = await store.db.workflow_events.find_one({"_id": event_id}, session=session)
        if event is None:
            return None
        if event["request_sha256"] != fingerprint:
            raise WorkflowError(409, "Idempotency key already used for another request")
        return WorkflowResult.model_validate(event["result"])

    async def transaction(session: Any) -> WorkflowResult:
        previous = await replay(session)
        if previous is not None:
            return previous
        identity = {"_id": site_id, "tenant": actor.tenant}
        site = await store.db.sites.find_one(identity, session=session)
        if site is None:
            raise WorkflowError(404, "Site not found")
        if site["revision"] != revision:
            raise WorkflowError(409, "Site revision is stale")
        updates = await mutation(site, session)
        saved = await store.db.sites.update_one(
            {**identity, "revision": revision}, {"$set": updates, "$inc": {"revision": 1}}, session=session
        )
        if saved.modified_count != 1:
            raise WorkflowError(409, "Site revision is stale")
        result = WorkflowResult.model_validate(
            {
                "site_id": site_id,
                "revision": revision + 1,
                "status": updates["status"],
                "collector_id": updates.get("collector_id", site.get("collector_id")),
                "facility_id": updates.get("facility_id", site.get("facility_id")),
            }
        )
        await store.db.workflow_events.insert_one(
            {
                "_id": event_id,
                **scope,
                "site_id": site_id,
                "actor_role": actor.role,
                "reason": reason,
                "request_sha256": fingerprint,
                "before": site["status"],
                "after": result.status,
                "result": result.model_dump(),
                "occurred_at": datetime.now(UTC),
            },
            session=session,
        )
        return result

    async with await store.client.start_session() as session:
        try:
            return await session.with_transaction(
                transaction, read_concern=ReadConcern("snapshot"), write_concern=WriteConcern("majority")
            )
        except DuplicateKeyError as error:
            previous = await replay()
            if previous is not None:
                return previous
            raise WorkflowError(409, "Recovery evidence or operation already exists") from error
