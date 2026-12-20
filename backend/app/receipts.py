"""Facility weighings are recorded exactly and independently reviewed."""

from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from .actors import IDENTIFIER, Actor
from .cleanup import Review
from .site_store import Document
from .workflow import WorkflowError

EvidenceKind = Literal["operational", "demo"]
RecoveryMaterial = Literal["plastic", "glass", "metal", "paper", "organic", "e_waste"]


class FacilityReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(ge=0, lt=2**63 - 1)
    external_id: str = Field(pattern=IDENTIFIER)
    evidence_sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")
    measured_at: AwareDatetime
    material: RecoveryMaterial
    gross_kg: Decimal = Field(gt=0, max_digits=9, decimal_places=3)
    tare_kg: Decimal = Field(ge=0, max_digits=9, decimal_places=3)
    net_kg: Decimal = Field(gt=0, max_digits=9, decimal_places=3)
    acknowledgement: Literal[True]
    dataset: EvidenceKind = "operational"

    @model_validator(mode="after")
    def reconcile_weights(self) -> "FacilityReceipt":
        if self.gross_kg - self.tare_kg != self.net_kg:
            raise ValueError("Net mass must equal gross minus tare")
        return self


def receipt_record(
    site: Document,
    actor: Actor,
    receipt: FacilityReceipt,
    now: datetime,
) -> Document:
    if actor.role != "recycler" or actor.id != site.get("facility_id"):
        raise WorkflowError(403, "Only the assigned recycler can acknowledge this receipt")
    if site["status"] != "DELIVERED" or site.get("cleanup_state") != "approved" or site.get("receipt_id"):
        raise WorkflowError(409, "Site must be delivered with approved cleanup and no active receipt")
    if not site["created_at"] <= receipt.measured_at <= now + timedelta(minutes=5):
        raise WorkflowError(422, "Receipt weighing time is outside the allowed range")
    identity = "/".join((actor.tenant, actor.id, receipt.external_id.casefold()))
    return {
        "_id": sha256(identity.encode()).hexdigest(),
        "tenant": actor.tenant,
        "site_id": site["_id"],
        "facility_id": actor.id,
        "external_id": receipt.external_id,
        "evidence_sha256": receipt.evidence_sha256.lower(),
        "gross_g": int(receipt.gross_kg * 1000),
        "tare_g": int(receipt.tare_kg * 1000),
        "net_g": int(receipt.net_kg * 1000),
        "material": receipt.material,
        "measured_at": receipt.measured_at,
        "receipt_state": "pending_review",
        "acknowledged": True,
        "dataset": receipt.dataset,
    }


def review_receipt(site: Document, receipt: Document | None, review: Review) -> Document:
    if site["status"] != "DELIVERED" or not receipt or receipt["receipt_state"] != "pending_review":
        raise WorkflowError(409, "No pending facility receipt")
    return {
        "status": "RECEIPT_VERIFIED" if review.accepted else "DELIVERED",
        "receipt_id": receipt["_id"] if review.accepted else None,
    }


def complete_recovery(site: Document, receipt: Document | None, review: Review) -> Document:
    if not review.accepted:
        raise WorkflowError(422, "Completion must be explicitly accepted")
    if site["status"] != "RECEIPT_VERIFIED" or not receipt or receipt["receipt_state"] != "verified":
        raise WorkflowError(409, "A verified facility receipt is required")
    return {"status": "VERIFIED"}
