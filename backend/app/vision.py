"""Validated image intake and detector contract."""

from dataclasses import dataclass
from io import BytesIO
from typing import Protocol

from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 12_000_000
IMAGE_TYPES = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}


class InvalidImage(ValueError):
    pass


class DetectorUnavailable(RuntimeError):
    pass


class Detection(BaseModel):
    label: str
    confidence: float = Field(ge=0, le=1)
    bbox: tuple[float, float, float, float]


class DetectionResult(BaseModel):
    detections: list[Detection]
    waste_present: bool | None
    model_version: str
    model_sha256: str
    evidence_type: str


@dataclass(frozen=True)
class ImageInput:
    pixels: Image.Image


def decode_image(data: bytes, mime: str) -> ImageInput:
    try:
        with Image.open(BytesIO(data), formats=list(IMAGE_TYPES.values())) as image:
            if image.format != IMAGE_TYPES[mime] or getattr(image, "is_animated", False):
                raise InvalidImage("Image format does not match the upload or is animated")
            if image.width * image.height > MAX_PIXELS:
                raise InvalidImage("Image exceeds the decoded pixel limit")
            image.load()
            return ImageInput(ImageOps.exif_transpose(image).convert("RGB"))
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError) as error:
        raise InvalidImage("Could not decode a supported still image") from error


class Detector(Protocol):
    def detect(self, image: ImageInput) -> DetectionResult: ...
