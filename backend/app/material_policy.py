"""Material evidence and versioned acceptance policy."""

import os
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, model_validator

from .domain import Material
from .vision import DetectionResult

Condition = Literal["clean", "contaminated", "unknown"]
LABELS: dict[str, Material] = {
    "plastic": "plastic",
    "plastic_bottle": "plastic",
    "plastic_bag": "plastic",
    "glass": "glass",
    "glass_bottle": "glass",
    "metal": "metal",
    "drinks_can": "metal",
    "paper": "paper",
    "paper_waste": "paper",
    "cardboard": "paper",
    "organic": "organic",
    "food_waste": "organic",
    "e_waste": "e_waste",
    "mixed": "mixed",
}
HAZARDS = {"e_waste", "medical_waste", "battery", "chemical_waste", "hazardous"}


class AcceptanceRule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    accepted: bool
    requires_clean: bool = True
    advice: str = Field(min_length=1, max_length=500)


class LocalPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    locality: str = Field(pattern=r"^[a-z0-9-]{1,64}$")
    version: str = Field(min_length=1, max_length=100)
    source: str = Field(min_length=1, max_length=500)
    effective_from: date
    effective_until: date
    rules: dict[Material, AcceptanceRule]

    @model_validator(mode="after")
    def check_period(self) -> "LocalPolicy":
        if self.effective_until < self.effective_from:
            raise ValueError("Policy expires before its effective date")
        return self


class MaterialAssessment(BaseModel):
    material: Material
    recyclable: bool | None = None
    measured_weight_kg: None = None
    reason: str
    advice: str
    locality: str
    policy_version: str | None
    policy_source: str | None
    condition: Condition
    evidence: DetectionResult


class PolicyUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def load_policies() -> dict[str, LocalPolicy]:
    configured = os.environ.get("WASTE_POLICY_PATH")
    if not configured:
        return {}
    try:
        with Path(configured).open("rb") as file:
            data = file.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            raise PolicyUnavailable("Policy file is too large")
        policies = TypeAdapter(list[LocalPolicy]).validate_json(data)
        if len({item.locality for item in policies}) != len(policies):
            raise PolicyUnavailable("Duplicate locality policies")
        return {item.locality: item for item in policies}
    except (OSError, ValidationError) as error:
        raise PolicyUnavailable("Cannot load the configured locality policies") from error


def assess_material(
    evidence: DetectionResult,
    locality: str,
    condition: Condition,
    policy: LocalPolicy | None,
    today: date,
) -> MaterialAssessment:
    material: Material = "unknown"
    active = policy if policy and policy.effective_from <= today <= policy.effective_until else None

    def result(reason: str, advice: str, recyclable: bool | None = None) -> MaterialAssessment:
        return MaterialAssessment(
            material=material,
            recyclable=recyclable,
            reason=reason,
            advice=advice,
            locality=locality,
            policy_version=active.version if active else None,
            policy_source=active.source if active else None,
            condition=condition,
            evidence=evidence,
        )

    strong = [item for item in evidence.detections if item.confidence >= 0.65]
    if any(item.label in HAZARDS for item in evidence.detections):
        return result("hazard_review", "Refer to a qualified reviewer before handling.")
    classes = {LABELS.get(item.label, "unknown") for item in strong}
    if not classes or classes == {"unknown"}:
        return result("uncertain_material", "Obtain a clearer photo or a reviewed material label.")
    if len(classes) > 1 or "mixed" in classes:
        material = "mixed"
        return result("mixed_or_conflicting", "Separate or review the materials before routing.")
    (material,) = classes
    if condition == "contaminated":
        return result("contamination_review", "Check the contamination with the receiving facility.")
    rule = active.rules.get(material) if active else None
    if rule is None:
        return result("missing_local_rule", "Confirm current acceptance with the receiving facility.")
    if rule.accepted and rule.requires_clean and condition != "clean":
        return result("condition_unconfirmed", "Confirm that the item is clean before routing.")
    return result("local_rule", rule.advice, rule.accepted)
