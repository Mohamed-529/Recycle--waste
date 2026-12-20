"""Evidence requirements for an independently reviewed cleanup."""

from datetime import datetime, timedelta
from math import asin, cos, radians, sin, sqrt
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from .actors import Actor
from .site_models import Point, PreparedEvidence, SiteReport
from .site_store import EARTH_RADIUS_M, Document
from .workflow import WorkflowError


class CleanupUpload(SiteReport):
    revision: int = Field(ge=0, lt=2**63 - 1)
    captured_at: AwareDatetime


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(ge=0, lt=2**63 - 1)
    reason: str = Field(min_length=3, max_length=500)
    accepted: bool


class CleanupReview(Review):
    same_scene: bool
    waste_reduced: bool


class CleanupSummary(BaseModel):
    site_id: str
    evidence_state: Literal["pending_review", "approved", "rejected"]
    model_hint: Literal["possible_reduction", "uncertain_scene", "uncertain_reduction"]
    before_count: int
    after_count: int


def distance_m(first: Point, second: Point) -> float:
    a_lon, a_lat = map(radians, first.coordinates)
    b_lon, b_lat = map(radians, second.coordinates)
    h = sin((a_lat - b_lat) / 2) ** 2 + cos(a_lat) * cos(b_lat) * sin((a_lon - b_lon) / 2) ** 2
    return 2 * EARTH_RADIUS_M * asin(sqrt(min(1.0, max(0.0, h))))


def validate_cleanup(site: Document, actor: Actor, data: CleanupUpload, now: datetime) -> None:
    if actor.role != "collector" or actor.id != site.get("collector_id"):
        raise WorkflowError(403, "Only the assigned collector can submit cleanup evidence")
    if site["status"] not in {"COLLECTED", "DELIVERED"} or site.get("cleanup_state") in {
        "pending_review",
        "approved",
    }:
        raise WorkflowError(409, "Site cannot receive new cleanup evidence")
    if data.accuracy_m > 25 or distance_m(Point.model_validate(site["location"]), data.location) > 50:
        raise WorkflowError(422, "Cleanup location or accuracy is outside the allowed range")
    if data.captured_at < site["created_at"] or not now - timedelta(
        hours=72
    ) <= data.captured_at <= now + timedelta(minutes=5):
        raise WorkflowError(422, "Cleanup capture time is outside the allowed range")


def cleanup_summary(site_id: str, before: PreparedEvidence, after: PreparedEvidence) -> CleanupSummary:
    if before.sha256 == after.sha256:
        raise WorkflowError(409, "Cleanup evidence repeats the before image")
    similar = (
        before.descriptor_version == after.descriptor_version
        and bool(before.descriptor)
        and len(before.descriptor) == len(after.descriptor)
        and sum(a * b for a, b in zip(before.descriptor, after.descriptor, strict=True)) >= 0.82
    )
    before_boxes = [box for box in before.detection.detections if box.confidence >= 0.65]
    after_boxes = [box for box in after.detection.detections if box.confidence >= 0.65]
    hint: Literal["possible_reduction", "uncertain_scene", "uncertain_reduction"] = "uncertain_scene"
    if similar:
        model_pair = before.detection.model_sha256 == after.detection.model_sha256
        hint = (
            "possible_reduction"
            if model_pair and 0 < len(after_boxes) < len(before_boxes)
            else "uncertain_reduction"
        )
    return CleanupSummary(
        site_id=site_id,
        evidence_state="pending_review",
        model_hint=hint,
        before_count=len(before_boxes),
        after_count=len(after_boxes),
    )


def cleanup_review(site: Document, review: CleanupReview) -> Document:
    if site.get("cleanup_state") != "pending_review" or site["status"] not in {"COLLECTED", "DELIVERED"}:
        raise WorkflowError(409, "No pending cleanup review")
    if review.accepted and not (review.same_scene and review.waste_reduced):
        raise WorkflowError(422, "Reviewer must confirm the same scene and reduced waste")
    return {"status": site["status"], "cleanup_state": "approved" if review.accepted else "rejected"}
