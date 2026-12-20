"""Authorized state changes for recovery dispatch."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Response
from pymongo.errors import PyMongoError

from .actors import IDENTIFIER, Actor, credentials, signed_in
from .site_api import get_site_store
from .site_models import Point
from .site_store import Document, SiteStore
from .workflow import StatusChange, WorkflowError, WorkflowResult, decide
from .workflow_store import mutate_site

router = APIRouter(prefix="/api/sites")


@router.patch("/{site_id}/status", response_model=WorkflowResult)
async def change_status(
    site_id: Annotated[str, Path(pattern=IDENTIFIER)],
    change: StatusChange,
    actor: Annotated[Actor, Depends(signed_in)],
    store: Annotated[SiteStore, Depends(get_site_store)],
    key: Annotated[str, Header(alias="Idempotency-Key", pattern=r"^[a-zA-Z0-9_-]{1,100}$")],
) -> WorkflowResult:
    roster = {item.id: item.role for item in credentials() if item.tenant == actor.tenant}

    async def apply(site: Document, session: Any) -> Document:
        return decide(site, actor, change, roster)

    try:
        return await mutate_site(
            store,
            actor,
            site_id,
            key,
            "status",
            change.revision,
            change.model_dump(mode="json"),
            change.reason,
            apply,
        )
    except WorkflowError as error:
        raise HTTPException(error.status, str(error)) from error
    except PyMongoError as error:
        raise HTTPException(503, "Recovery storage is temporarily unavailable") from error


class AssignmentDetails(WorkflowResult):
    location: Point


@router.get("/{site_id}/assignment", response_model=AssignmentDetails)
async def assignment_details(
    response: Response,
    site_id: Annotated[str, Path(pattern=IDENTIFIER)],
    actor: Annotated[Actor, Depends(signed_in)],
    store: Annotated[SiteStore, Depends(get_site_store)],
) -> AssignmentDetails:
    try:
        site = await store.db.sites.find_one({"_id": site_id, "tenant": actor.tenant})
    except PyMongoError as error:
        raise HTTPException(503, "Recovery storage is temporarily unavailable") from error
    if not site:
        raise HTTPException(404, "Site not found")
    if actor.role not in {"dispatcher", "verifier"} and actor.id not in {
        site.get("collector_id"),
        site.get("facility_id"),
    }:
        raise HTTPException(404, "Site not found")
    response.headers["Cache-Control"] = "no-store"
    return AssignmentDetails.model_validate(
        {
            **site,
            "site_id": site_id,
            "collector_id": site.get("collector_id"),
            "facility_id": site.get("facility_id"),
        }
    )
