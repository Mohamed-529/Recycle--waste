from typing import Literal

from pydantic import BaseModel, Field

Material = Literal["plastic", "glass", "metal", "paper", "organic", "e_waste", "mixed", "unknown"]


class Observation(BaseModel):
    material: Material
    confidence: float = Field(ge=0, le=1)
    # This endpoint is intentionally manual-only until server-side vision is implemented.
    source: Literal["user_supplied"] = "user_supplied"


class AssessmentRequest(BaseModel):
    observations: list[Observation] = Field(min_length=1, max_length=10)
    contaminated: bool = False


class Assessment(BaseModel):
    material: Material
    confidence: float
    decision: Literal["assessed", "needs_review"]
    recyclable: bool | None
    advice: str
    evidence_type: Literal["user_supplied"]
    model_verified: bool = False


def assess(request: AssessmentRequest) -> Assessment:
    # A deterministic policy fixture, NOT AI detection or a trained confidence estimate.
    scores: dict[Material, float] = {}
    for item in request.observations:
        scores[item.material] = max(scores.get(item.material, 0.0), item.confidence)
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    material, confidence = ranked[0]
    runner_up = ranked[1][1] if len(ranked) > 1 else 0.0
    ambiguous = confidence < 0.65 or (runner_up >= 0.50 and confidence - runner_up < 0.15)
    risky = material in {"e_waste", "mixed", "unknown"} or request.contaminated
    if ambiguous or risky:
        reason = (
            "Conflicting or low-confidence observations: human inspection required."
            if ambiguous
            else "Material requires specialized handling or contamination review."
        )
        return Assessment(
            material=material,
            confidence=confidence,
            decision="needs_review",
            recyclable=None,
            advice=reason,
            evidence_type="user_supplied",
        )
    advice = {
        "plastic": "Check local resin acceptance; clean and dry before collection.",
        "glass": "Separate intact glass; follow local accepted-glass rules.",
        "metal": "Keep metal separate and remove residue.",
        "paper": "Keep paper clean and dry.",
        "organic": "Route to composting or approved organic collection.",
    }[material]
    return Assessment(
        material=material,
        confidence=confidence,
        decision="assessed",
        recyclable=True,
        advice=advice,
        evidence_type="user_supplied",
    )
