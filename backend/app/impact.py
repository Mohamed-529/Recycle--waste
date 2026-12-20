"""Versioned, operator-supplied impact factors and exact impact totals."""

import os
from datetime import UTC, date, timedelta
from decimal import ROUND_HALF_EVEN, Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    TypeAdapter,
    ValidationError,
    model_validator,
)

from .actors import IDENTIFIER
from .receipts import EvidenceKind, RecoveryMaterial

FACTOR_LIMIT = Decimal("1000000")


class Factor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tenant: str = Field(pattern=IDENTIFIER)
    material: RecoveryMaterial
    region: str = Field(min_length=1, max_length=100)
    source: HttpUrl
    version: str = Field(min_length=1, max_length=100)
    baseline: str = Field(min_length=1, max_length=200)
    alternative: str = Field(min_length=1, max_length=200)
    effective_from: date
    effective_until: date
    unit: Literal["kgCO2e/kg"]
    avoided: Decimal = Field(ge=-FACTOR_LIMIT, le=FACTOR_LIMIT, decimal_places=6)
    low: Decimal = Field(ge=-FACTOR_LIMIT, le=FACTOR_LIMIT, decimal_places=6)
    high: Decimal = Field(ge=-FACTOR_LIMIT, le=FACTOR_LIMIT, decimal_places=6)

    @model_validator(mode="after")
    def validate_bounds(self) -> "Factor":
        if self.effective_until < self.effective_from or not self.low <= self.avoided <= self.high:
            raise ValueError("Invalid factor date or uncertainty range")
        return self


class Window(BaseModel):
    start: AwareDatetime
    end: AwareDatetime
    dataset: EvidenceKind = "operational"

    @model_validator(mode="after")
    def validate_range(self) -> "Window":
        self.start = self.start.astimezone(UTC)
        self.end = self.end.astimezone(UTC)
        if not timedelta(0) < self.end - self.start <= timedelta(days=366):
            raise ValueError("Use a positive reporting period of at most 366 days")
        return self


class EstimatedImpact(BaseModel):
    kg_co2e: Decimal
    low_kg_co2e: Decimal
    high_kg_co2e: Decimal
    factor: Factor


class MaterialImpact(BaseModel):
    material: RecoveryMaterial
    measured_diverted_kg: Decimal
    verified_receipts: int
    estimate: EstimatedImpact | None


class ImpactSummary(BaseModel):
    window: Window
    measured_diverted_kg: Decimal
    verified_receipts: int
    modeled_kg_co2e: Decimal | None
    estimated_volume_m3: None = None
    materials: list[MaterialImpact]


class FactorsUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def load_factors() -> tuple[Factor, ...]:
    path = os.environ.get("WASTE_IMPACT_FACTORS_PATH")
    if not path:
        return ()
    try:
        with Path(path).open("rb") as file:
            raw = file.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError("Factor file is too large")
        return tuple(TypeAdapter(list[Factor]).validate_json(raw))
    except (OSError, ValueError, ValidationError) as error:
        raise FactorsUnavailable("Cannot load configured impact factors") from error


def estimate(kg: Decimal, candidates: list[Factor], window: Window) -> EstimatedImpact | None:
    last_day = (window.end - timedelta(microseconds=1)).date()
    matches = [
        f for f in candidates if f.effective_from <= window.start.date() <= last_day <= f.effective_until
    ]
    if len(matches) != 1:
        return None
    (factor,) = matches
    return EstimatedImpact(
        kg_co2e=rounded(kg * factor.avoided),
        low_kg_co2e=rounded(kg * factor.low),
        high_kg_co2e=rounded(kg * factor.high),
        factor=factor,
    )


def rounded(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.001"), rounding=ROUND_HALF_EVEN)


def summarize(
    rows: list[tuple[RecoveryMaterial, Decimal, int]],
    factors: tuple[Factor, ...],
    tenant: str,
    window: Window,
) -> ImpactSummary:
    materials = []
    for material, grams, count in rows:
        kg = rounded(grams / 1000)
        item = estimate(kg, [f for f in factors if f.material == material and f.tenant == tenant], window)
        materials.append(
            MaterialImpact(material=material, measured_diverted_kg=kg, verified_receipts=count, estimate=item)
        )
    estimates = [item.estimate.kg_co2e for item in materials if item.estimate is not None]
    return ImpactSummary(
        window=window,
        measured_diverted_kg=sum((item.measured_diverted_kg for item in materials), Decimal("0.000")),
        verified_receipts=sum(item.verified_receipts for item in materials),
        modeled_kg_co2e=sum(estimates, Decimal("0.000"))
        if materials and len(estimates) == len(materials)
        else None,
        materials=materials,
    )
