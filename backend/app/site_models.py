"""Canonical report evidence. Original photos and metadata are discarded."""

from hashlib import sha256
from io import BytesIO
from typing import Literal

import numpy as np
from PIL import Image, ImageFilter
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .vision import DetectionResult, ImageInput

DESCRIPTOR_VERSION = "grey-grid-v1"


class Point(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["Point"] = "Point"
    coordinates: tuple[float, float]

    @field_validator("coordinates")
    @classmethod
    def check_coordinates(cls, point: tuple[float, float]) -> tuple[float, float]:
        lon, lat = point
        if not -180 <= lon <= 180 or not -90 <= lat <= 90:
            raise ValueError("Expected longitude and latitude in degrees")
        return point


class SiteReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    location: Point
    accuracy_m: float = Field(gt=0, le=1000)
    consent: Literal[True]
    evidence_sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")


class ReportResult(BaseModel):
    report_id: str
    site_id: str
    disposition: Literal["created", "merged", "needs_review"]


class Feature(BaseModel):
    type: Literal["Feature"] = "Feature"
    id: str
    geometry: Point
    properties: dict[str, str]


class Features(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[Feature]


class PreparedEvidence(BaseModel):
    sha256: str
    preview_jpeg: bytes
    descriptor: list[float]
    descriptor_version: str = DESCRIPTOR_VERSION
    detection: DetectionResult


def prepare_evidence(image: ImageInput, detection: DetectionResult) -> PreparedEvidence:
    frame = image.pixels.copy()
    frame.thumbnail((640, 640))
    sample = np.asarray(frame.convert("L").resize((8, 8), Image.Resampling.BOX), dtype=np.float64)
    centered = sample.flatten() - sample.mean()
    length = float(np.linalg.norm(centered))
    blurred = frame.filter(ImageFilter.GaussianBlur(radius=16))
    with BytesIO() as buffer:
        blurred.save(buffer, format="JPEG", quality=75)
        preview = buffer.getvalue()
    return PreparedEvidence(
        sha256=sha256(f"{frame.width}x{frame.height}:".encode() + frame.tobytes()).hexdigest(),
        preview_jpeg=preview,
        descriptor=[float(value / length) for value in centered] if length else [],
        detection=detection,
    )
