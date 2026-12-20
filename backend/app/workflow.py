"""Recovery transitions and role/assignment checks."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .actors import IDENTIFIER, Actor, Role
from .site_store import Document

Status = Literal[
    "REPORTED",
    "TRIAGED",
    "ASSIGNED",
    "ACCEPTED",
    "IN_TRANSIT",
    "COLLECTED",
    "DELIVERED",
    "RECEIPT_VERIFIED",
    "VERIFIED",
    "REJECTED",
    "CANCELLED",
    "NEEDS_REVIEW",
    "DISPUTED",
]
TRANSITIONS: dict[str, set[Status]] = {
    "REPORTED": {"TRIAGED", "NEEDS_REVIEW", "REJECTED"},
    "NEEDS_REVIEW": {"TRIAGED", "REJECTED", "CANCELLED"},
    "TRIAGED": {"ASSIGNED", "CANCELLED", "REJECTED"},
    "ASSIGNED": {"ACCEPTED", "CANCELLED", "NEEDS_REVIEW"},
    "ACCEPTED": {"IN_TRANSIT", "CANCELLED"},
    "IN_TRANSIT": {"COLLECTED", "DISPUTED", "CANCELLED"},
    "COLLECTED": {"DELIVERED", "DISPUTED"},
    "DELIVERED": {"DISPUTED"},
    "RECEIPT_VERIFIED": {"DISPUTED"},
    "DISPUTED": {"TRIAGED", "CANCELLED"},
}
COLLECTOR_STATES = {"ACCEPTED", "IN_TRANSIT", "COLLECTED", "DELIVERED"}


class WorkflowError(ValueError):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


class StatusChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Status
    revision: int = Field(ge=0, lt=2**63 - 1)
    reason: str = Field(min_length=3, max_length=500)
    collector_id: str | None = Field(default=None, pattern=IDENTIFIER)
    facility_id: str | None = Field(default=None, pattern=IDENTIFIER)


class WorkflowResult(BaseModel):
    site_id: str
    status: Status
    revision: int
    collector_id: str | None
    facility_id: str | None


def decide(
    site: Document,
    actor: Actor,
    change: StatusChange,
    roster: dict[str, Role],
) -> Document:
    wanted = change.status
    if wanted in COLLECTOR_STATES or (wanted == "DISPUTED" and actor.role == "collector"):
        if actor.role != "collector" or site.get("collector_id") != actor.id:
            raise WorkflowError(403, "Only the assigned collector can record this transition")
    elif actor.role != "dispatcher":
        raise WorkflowError(403, "Only a dispatcher can record this transition")
    if wanted not in TRANSITIONS.get(site["status"], set()):
        raise WorkflowError(409, "Transition is not allowed from the current state")
    if wanted == "ASSIGNED":
        collector = change.collector_id
        facility = change.facility_id
        if (
            collector is None
            or facility is None
            or roster.get(collector) != "collector"
            or roster.get(facility) != "recycler"
        ):
            raise WorkflowError(422, "Assign a collector and recycler from this tenant")
        return {"status": wanted, "collector_id": collector, "facility_id": facility}
    if change.collector_id is not None or change.facility_id is not None:
        raise WorkflowError(422, "Assignment identities are accepted only when assigning")
    if wanted == "TRIAGED":
        return {
            "status": wanted,
            "collector_id": None,
            "facility_id": None,
            "review_required": False,
            "cleanup_id": None,
            "cleanup_state": None,
            "receipt_id": None,
        }
    return {"status": wanted}
